"""Защита секретов приложения (AES-GCM с локальным ключом) и TOTP-коды. Одинаково на всех ОС."""
from __future__ import annotations

import base64
import binascii
import hashlib
import hmac
import os
import re
import secrets
import struct
import time
from pathlib import Path
from typing import Optional
from urllib.parse import quote, urlencode

_TOTP_CODE_PATTERN = re.compile(r"\d{6}")
_TOTP_PERIOD_SECONDS = 30


def generate_secret() -> str:
    return base64.b32encode(secrets.token_bytes(20)).decode("ascii").rstrip("=")


def code_for_step(secret: str, step: int) -> str:
    if step < 0:
        raise ValueError("TOTP step must be non-negative")
    key = base64.b32decode(secret + "=" * ((-len(secret)) % 8), casefold=True)
    digest = hmac.new(key, struct.pack(">Q", step), hashlib.sha1).digest()
    offset = digest[-1] & 0x0F
    binary = int.from_bytes(digest[offset:offset + 4], "big") & 0x7FFFFFFF
    return f"{binary % 1_000_000:06d}"


def matching_step(secret: str, code: str, now: Optional[float] = None) -> Optional[int]:
    if not _TOTP_CODE_PATTERN.fullmatch(code or ""):
        return None
    current_step = int((time.time() if now is None else now) // _TOTP_PERIOD_SECONDS)
    for step in range(max(0, current_step - 1), current_step + 2):
        try:
            if hmac.compare_digest(code_for_step(secret, step), code):
                return step
        except (binascii.Error, ValueError):
            return None
    return None


def provisioning_uri(secret: str, account: str, issuer: str = "Legends of Parma") -> str:
    label = quote(f"{issuer}:{account}", safe="")
    query = urlencode({
        "secret": secret,
        "issuer": issuer,
        "algorithm": "SHA1",
        "digits": 6,
        "period": _TOTP_PERIOD_SECONDS,
    })
    return f"otpauth://totp/{label}?{query}"


LOCAL_SECRET_PREFIX = "local:v1:"
_LOCAL_SECRET_AAD = b"legends-parma-secret"
_LOCAL_KEY_FILE = "secret.key"


def _local_key_path() -> Path:
    """Файл ключа защиты секретов в каталоге настроек пользователя (права 600 там, где ОС их поддерживает)."""
    override = os.getenv("LP_SECRET_KEY_FILE")
    if override:
        return Path(override)
    from config import user_config_path

    return user_config_path() / _LOCAL_KEY_FILE


def _local_key() -> bytes:
    path = _local_key_path()
    if path.exists():
        key = path.read_bytes()
    else:
        path.parent.mkdir(parents=True, exist_ok=True)
        key = secrets.token_bytes(32)
        try:
            fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        except FileExistsError:
            return _local_key()
        with os.fdopen(fd, "wb") as fh:
            fh.write(key)
    if len(key) != 32:
        raise RuntimeError("Повреждён файл ключа защиты секретов")
    return key


def _local_protect(value: str) -> str:
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM

    nonce = secrets.token_bytes(12)
    sealed = AESGCM(_local_key()).encrypt(nonce, value.encode("utf-8"), _LOCAL_SECRET_AAD)
    return LOCAL_SECRET_PREFIX + base64.b64encode(nonce + sealed).decode("ascii")


def _local_unprotect(value: str) -> str:
    from cryptography.exceptions import InvalidTag
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM

    raw = base64.b64decode(value.removeprefix(LOCAL_SECRET_PREFIX), validate=True)
    if len(raw) <= 12:
        raise ValueError("Неверный формат защищённого секрета")
    try:
        plain = AESGCM(_local_key()).decrypt(raw[:12], raw[12:], _LOCAL_SECRET_AAD)
    except InvalidTag as exc:
        raise ValueError("Не удалось расшифровать секрет (ключ другой или данные повреждены)") from exc
    return plain.decode("utf-8")


def protect_secret(value: str) -> str:
    """Шифрует секрет AES-GCM с локальным ключом. Одинаково на Windows, Linux и macOS."""
    return _local_protect(value)


def unprotect_secret(value: str) -> str:
    """Расшифровывает секрет. Записи старого формата (Windows DPAPI) не читаются: их нужно ввести заново."""
    if value.startswith(LOCAL_SECRET_PREFIX):
        return _local_unprotect(value)
    if value.startswith("dpapi:"):
        raise ValueError("Секрет записан старым способом защиты и не читается. Введите его заново.")
    raise ValueError("Неверный формат защищённого секрета")
