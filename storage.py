"""Программный слой над SQLite: схема, сеансы, зашифрованные измерения."""

import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from math import isclose, isfinite
from pathlib import Path

from security import encrypt_measurement, decrypt_measurement

SCHEMA = Path(__file__).resolve().parent / "docs" / "schema.sql"


@contextmanager
def connect(db_path, create=False):
    """Открыть соединение, включить внешние ключи; всегда закрыть."""
    path = Path(db_path)
    if create:
        path.parent.mkdir(parents=True, exist_ok=True)
    else:
        if not path.is_file():
            raise FileNotFoundError(f"Database not found: {path}")
    mode = "rwc" if create else "rw"
    connection = sqlite3.connect(path.resolve().as_uri() + "?mode=" + mode,
                                 uri=True)
    connection.row_factory = sqlite3.Row
    try:
        connection.execute("PRAGMA foreign_keys = ON")
        with connection:
            yield connection
    finally:
        connection.close()


def initialize(db_path):
    """Создать все таблицы, если они ещё не существуют."""
    with connect(db_path, create=True) as db:
        db.executescript(SCHEMA.read_text(encoding="utf-8"))


def save_session(db_path, cipher, quantized, filtered,
                 sample_rate_hz, window_size, quantization_step,
                 sensor_name="Virtual temperature sensor"):
    """Принять результаты обработки и атомарно записать новый сеанс."""
    if len(quantized) != len(filtered) or not quantized:
        raise ValueError("Signal lengths must match and be nonzero")
    if (not isfinite(sample_rate_hz) or sample_rate_hz <= 0
            or type(window_size) is not int or window_size < 1
            or not isfinite(quantization_step) or quantization_step <= 0):
        raise ValueError("Invalid session parameters")
    started_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
    # Подготовка токенов до транзакции: открытые температуры не идут в SQL.
    tokens = []
    for i, ((t_raw, raw), (t_filtered, smooth)) in enumerate(
            zip(quantized, filtered)):
        if t_raw != t_filtered or not isclose(
                t_raw, i / sample_rate_hz, rel_tol=0, abs_tol=1e-9):
            raise ValueError("Invalid or mismatched sample times")
        tokens.append((i, encrypt_measurement(cipher, raw, smooth)))

    with connect(db_path) as db:
        # Не допустить смешивания данных с разными ключами.
        old = db.execute("SELECT encrypted_payload FROM measurements LIMIT 1").fetchone()
        if old is not None:
            decrypt_measurement(cipher, old["encrypted_payload"])
        db.execute("INSERT OR IGNORE INTO sensors(name) VALUES (?)", (sensor_name,))
        sensor_id = db.execute("SELECT id FROM sensors WHERE name = ?",
                               (sensor_name,)).fetchone()["id"]
        session_id = db.execute(
            """INSERT INTO sessions(sensor_id, started_at, sample_rate_hz,
                      window_size, quantization_step) VALUES (?, ?, ?, ?, ?)""",
            (sensor_id, started_at, sample_rate_hz,
             window_size, quantization_step)).lastrowid
        db.executemany(
            """INSERT INTO measurements(session_id, sample_index, encrypted_payload)
               VALUES (?, ?, ?)""",
            [(session_id, i, token) for i, token in tokens])
    return session_id


def list_sessions(db_path):
    """Вернуть метаданные сеансов и количество измерений."""
    with connect(db_path) as db:
        return db.execute(
            """SELECT s.id, sensors.name, s.started_at, s.sample_rate_hz,
                      s.window_size, s.quantization_step, COUNT(m.id) AS sample_count
               FROM sessions s JOIN sensors ON sensors.id = s.sensor_id
               LEFT JOIN measurements m ON m.session_id = s.id
               GROUP BY s.id ORDER BY s.id""").fetchall()


def load_session(db_path, cipher, session_id):
    """Прочитать токены по порядку, расшифровать и восстановить время."""
    with connect(db_path) as db:
        session = db.execute("SELECT * FROM sessions WHERE id = ?",
                             (session_id,)).fetchone()
        if session is None:
            raise ValueError(f"Session not found: {session_id}")
        rows = db.execute(
            """SELECT sample_index, encrypted_payload FROM measurements
               WHERE session_id = ? ORDER BY sample_index""",
            (session_id,)).fetchall()
    if not rows:
        raise ValueError("Session has no measurements")
    quantized, filtered = [], []
    for i, row in enumerate(rows):
        if row["sample_index"] != i:
            raise ValueError("Missing or invalid sample index")
        t = i / session["sample_rate_hz"]
        raw, smooth = decrypt_measurement(cipher, row["encrypted_payload"])
        quantized.append((t, raw))
        filtered.append((t, smooth))
    return session, quantized, filtered


def inspect_encrypted(db_path, session_id, limit=3):
    """Посмотреть реальные BLOB из SQLite без ключа и расшифрования."""
    with connect(db_path) as db:
        return db.execute(
            """SELECT sample_index, typeof(encrypted_payload) AS data_type,
                      length(encrypted_payload) AS size, encrypted_payload
               FROM measurements WHERE session_id = ?
               ORDER BY sample_index LIMIT ?""",
            (session_id, limit)).fetchall()


def check_integrity(db_path):
    """Проверить целостность SQLite и соблюдение внешних ключей."""
    with connect(db_path) as db:
        integrity = [row[0] for row in db.execute("PRAGMA integrity_check")]
        foreign_keys = db.execute("PRAGMA foreign_key_check").fetchall()
    return integrity == ["ok"] and not foreign_keys
