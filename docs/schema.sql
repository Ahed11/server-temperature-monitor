-- SQLite: реализация схемы ЛР1 (ЛР4).
PRAGMA foreign_keys = ON;
CREATE TABLE IF NOT EXISTS sensors (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL UNIQUE
);
CREATE TABLE IF NOT EXISTS sessions (
    id INTEGER PRIMARY KEY,
    sensor_id INTEGER NOT NULL REFERENCES sensors(id),
    started_at TEXT NOT NULL,
    sample_rate_hz REAL NOT NULL CHECK(sample_rate_hz > 0),
    window_size INTEGER NOT NULL CHECK(window_size >= 1),
    quantization_step REAL NOT NULL CHECK(quantization_step > 0)
);
CREATE TABLE IF NOT EXISTS measurements (
    id INTEGER PRIMARY KEY,
    session_id INTEGER NOT NULL REFERENCES sessions(id),
    sample_index INTEGER NOT NULL CHECK(sample_index >= 0),
    encrypted_payload BLOB NOT NULL,
    UNIQUE (session_id, sample_index)
);
