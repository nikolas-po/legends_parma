"""Windows DPAPI helpers for application secrets."""
from __future__ import annotations

import base64
import binascii
import ctypes
import hashlib
import hmac
import os
import re
import secrets
import struct
import time
from ctypes import wintypes
from typing import Optional
from urllib.parse import quote, urlencode

SECRET_PREFIX = "dpapi:v1:"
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


class _DataBlob(ctypes.Structure):
    _fields_ = [
        ("cbData", wintypes.DWORD),
        ("pbData", ctypes.POINTER(ctypes.c_ubyte)),
    ]


def _dpapi_transform(value: bytes, protect: bool) -> bytes:
    if os.name != "nt":
        raise RuntimeError("Защита секретов доступна только в Windows")
    source = ctypes.create_string_buffer(value, len(value))
    input_blob = _DataBlob(
        len(value), ctypes.cast(source, ctypes.POINTER(ctypes.c_ubyte))
    )
    output_blob = _DataBlob()
    crypt32 = ctypes.WinDLL("crypt32", use_last_error=True)
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    if protect:
        transform = crypt32.CryptProtectData
        transform.argtypes = [
            ctypes.POINTER(_DataBlob), wintypes.LPCWSTR, ctypes.POINTER(_DataBlob),
            ctypes.c_void_p, ctypes.c_void_p, wintypes.DWORD, ctypes.POINTER(_DataBlob),
        ]
        ok = transform(
            ctypes.byref(input_blob), "Legends Parma protected secret", None, None, None,
            0x1, ctypes.byref(output_blob),
        )
    else:
        transform = crypt32.CryptUnprotectData
        transform.argtypes = [
            ctypes.POINTER(_DataBlob), ctypes.POINTER(wintypes.LPWSTR),
            ctypes.POINTER(_DataBlob), ctypes.c_void_p, ctypes.c_void_p,
            wintypes.DWORD, ctypes.POINTER(_DataBlob),
        ]
        ok = transform(
            ctypes.byref(input_blob), None, None, None, None, 0x1,
            ctypes.byref(output_blob),
        )
    transform.restype = wintypes.BOOL
    if not ok:
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        return ctypes.string_at(output_blob.pbData, output_blob.cbData)
    finally:
        kernel32.LocalFree.argtypes = [ctypes.c_void_p]
        kernel32.LocalFree.restype = ctypes.c_void_p
        kernel32.LocalFree(output_blob.pbData)


def protect_secret(value: str) -> str:
    protected = _dpapi_transform(value.encode("utf-8"), protect=True)
    return SECRET_PREFIX + base64.b64encode(protected).decode("ascii")


def unprotect_secret(value: str) -> str:
    if not value.startswith(SECRET_PREFIX):
        raise ValueError("Неверный формат защищённого секрета")
    protected = base64.b64decode(value.removeprefix(SECRET_PREFIX), validate=True)
    return _dpapi_transform(protected, protect=False).decode("utf-8")
