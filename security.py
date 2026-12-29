"""Шифрование числовых измерений; ключ хранится отдельным файлом."""

import json
import os
from math import isfinite
from pathlib import Path

from cryptography.fernet import Fernet


def load_cipher(key_path, create=False):
    """Загрузить ключ; создать новый только при первом запуске."""
    path = Path(key_path)
    if not path.exists():
        if not create:
            raise FileNotFoundError(f"Key file not found: {path}")
        path.parent.mkdir(parents=True, exist_ok=True)
        # O_EXCL не позволяет перезаписать существующий ключ.
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "wb") as file:
            file.write(Fernet.generate_key())
    return Fernet(path.read_bytes().strip())


def _validate(raw_c, filtered_c):
    for value in (raw_c, filtered_c):
        if type(value) not in (int, float) or not isfinite(value):
            raise ValueError("Temperature must be a finite number")


def encrypt_measurement(cipher, raw_c, filtered_c):
    """Преобразовать пару температур в JSON и зашифровать её."""
    _validate(raw_c, filtered_c)
    payload = json.dumps({"raw_c": raw_c, "filtered_c": filtered_c},
                         allow_nan=False, separators=(",", ":")).encode("utf-8")
    return cipher.encrypt(payload)


def decrypt_measurement(cipher, token):
    """Проверить подлинность токена Fernet и восстановить пару значений."""
    payload = json.loads(cipher.decrypt(token).decode("utf-8"))
    if not isinstance(payload, dict) or set(payload) != {"raw_c", "filtered_c"}:
        raise ValueError("Invalid measurement payload")
    raw_c, filtered_c = payload["raw_c"], payload["filtered_c"]
    _validate(raw_c, filtered_c)
    return raw_c, filtered_c
