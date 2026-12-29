import sqlite3
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from cryptography.fernet import Fernet, InvalidToken

from main import run_session
from security import load_cipher, encrypt_measurement, decrypt_measurement
from storage import (connect, initialize, save_session, list_sessions, load_session,
                     inspect_encrypted, check_integrity)


class StorageTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.db = self.root / "temperature.sqlite3"
        self.key = self.root / "secrets" / "fernet.key"
        self.cipher = load_cipher(self.key, create=True)
        initialize(self.db)
        _, _, self.quantized, self.filtered = run_session()

    def save(self, cipher=None):
        return save_session(self.db, cipher or self.cipher,
                            self.quantized, self.filtered, 1, 5, 0.1)

    def test_cipher_roundtrip(self):
        t1 = encrypt_measurement(self.cipher, 24.5, 24.25)
        t2 = encrypt_measurement(self.cipher, 24.5, 24.25)
        self.assertNotEqual(t1, t2)
        self.assertNotIn(b"raw_c", t1)
        self.assertEqual(decrypt_measurement(self.cipher, t1), (24.5, 24.25))
        self.assertEqual(decrypt_measurement(load_cipher(self.key), t2), (24.5, 24.25))

    def test_wrong_key_and_tampering(self):
        token = encrypt_measurement(self.cipher, 24, 24)
        with self.assertRaises(InvalidToken):
            decrypt_measurement(Fernet(Fernet.generate_key()), token)
        damaged = bytearray(token)
        damaged[20] = ord("A") if damaged[20] != ord("A") else ord("B")
        with self.assertRaises(InvalidToken):
            decrypt_measurement(self.cipher, bytes(damaged))

    def test_full_roundtrip_and_blob(self):
        session_id = self.save()
        metadata, raw, filtered = load_session(self.db, load_cipher(self.key), session_id)
        self.assertEqual(raw, self.quantized)
        self.assertEqual(filtered, self.filtered)
        self.assertEqual(metadata["sample_rate_hz"], 1)
        self.assertTrue(metadata["started_at"].endswith("+00:00"))
        rows = inspect_encrypted(self.db, session_id, limit=120)
        self.assertEqual(len(rows), 120)
        self.assertTrue(all(r["data_type"] == "blob" for r in rows))
        self.assertTrue(all(b"raw_c" not in r["encrypted_payload"] for r in rows))
        self.assertTrue(check_integrity(self.db))

    def test_multiple_sessions(self):
        first, second = self.save(), self.save()
        self.assertNotEqual(first, second)
        self.assertEqual([r["sample_count"] for r in list_sessions(self.db)], [120, 120])
        with connect(self.db) as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM sensors").fetchone()[0], 1)
        self.assertNotEqual(inspect_encrypted(self.db, first)[0]["encrypted_payload"],
                            inspect_encrypted(self.db, second)[0]["encrypted_payload"])

    def test_constraints(self):
        sid = self.save()
        for parent, index in [(sid, 0), (9999, 0), (sid, -1)]:
            with self.assertRaises(sqlite3.IntegrityError):
                with connect(self.db) as db:
                    db.execute("INSERT INTO measurements(session_id, sample_index, "
                               "encrypted_payload) VALUES (?, ?, ?)", (parent, index, b'x'))
        self.assertTrue(check_integrity(self.db))

    def test_invalid_input_no_partial_write(self):
        with self.assertRaises(ValueError):
            save_session(self.db, self.cipher, self.quantized[:-1], self.filtered, 1, 5, 0.1)
        self.assertEqual(list_sessions(self.db), [])
        altered = [(99, self.filtered[0][1])] + self.filtered[1:]
        with self.assertRaises(ValueError):
            save_session(self.db, self.cipher, self.quantized, altered, 1, 5, 0.1)
        self.assertEqual(list_sessions(self.db), [])

    def test_wrong_key_cannot_append(self):
        self.save()
        with self.assertRaises(InvalidToken):
            self.save(Fernet(Fernet.generate_key()))
        self.assertEqual(len(list_sessions(self.db)), 1)

    def test_history_cli_and_missing_key(self):
        sid = self.save()
        main = Path(__file__).resolve().parents[1] / "main.py"
        base = [sys.executable, str(main), "--db", str(self.db),
                "--key", str(self.key), "--no-show", "--output-dir", str(self.root)]
        history = subprocess.run(base + ["--history", str(sid)],
                                 check=True, capture_output=True, text=True)
        self.assertIn("Recovered measurements: 120", history.stdout)
        self.assertTrue((self.root / f"history_session_{sid}.png").read_bytes().startswith(b"\x89PNG"))
        self.key.unlink()
        inspect = subprocess.run(base + ["--inspect", str(sid)],
                                 check=True, capture_output=True, text=True)
        self.assertIn("type=blob", inspect.stdout)
        missing = subprocess.run(base, capture_output=True, text=True)
        self.assertNotEqual(missing.returncode, 0)
        self.assertFalse(self.key.exists())


if __name__ == "__main__":
    unittest.main()
