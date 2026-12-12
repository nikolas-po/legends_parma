"""Секреты приложения (токен бота, ключи внешних сервисов): хранятся в локальной базе приложения
в зашифрованном виде (AES-256-GCM, ключ приложения). Одинаково на Windows, Linux и macOS."""
from __future__ import annotations

import logging
import re

from connection import delete_setting, get_setting, set_setting
from security import protect_secret, unprotect_secret

log = logging.getLogger("legends_parma")

NAME_RE = re.compile(r"^[a-z][a-z0-9_]{0,40}$")
BOT_TOKEN = "bot_token"


def _key(name: str) -> str:
    if not NAME_RE.match(name):
        raise ValueError(f"Недопустимое имя секрета: {name}")
    return "secret:" + name


def set_secret(name: str, value: str) -> None:
    """Сохраняет секрет зашифрованным; пустое значение удаляет его."""
    value = (value or "").strip()
    if value:
        set_setting(_key(name), protect_secret(value))
    else:
        delete_setting(_key(name))


def get_secret(name: str) -> str:
    raw = get_setting(_key(name), "")
    if not raw:
        return ""
    try:
        return unprotect_secret(raw)
    except ValueError:
        log.warning("Секрет %s не расшифровался (ключ сменён); его нужно ввести заново", name)
        return ""


def has_secret(name: str) -> bool:
    return bool(get_setting(_key(name), ""))


def secret_hint(name: str) -> str:
    """Короткая подсказка для интерфейса: последние 4 символа, без раскрытия секрета."""
    value = get_secret(name)
    if not value:
        return ""
    return "…" + value[-4:] if len(value) > 4 else "•••"
