"""Уведомления о бэкапах через Telegram Bot API.

Токен бота хранится в secrets_store (зашифрованно, в окне «Настройки» → «Токен бота»).
Chat ID задаётся в настройках бэкапа. Сообщения не содержат паролей и содержимого базы.
Ошибки отправки не прерывают бэкап: они записываются в журнал без токена.
"""
from __future__ import annotations

import json
import logging
import re
import urllib.error
import urllib.parse
import urllib.request
from typing import Optional

import secrets_store

log = logging.getLogger(__name__)

API_URL = "https://api.telegram.org/bot{token}/sendMessage"
TIMEOUT_SECONDS = 15
MAX_TEXT = 4000
CHAT_ID_RE = re.compile(r"^(-?\d{1,20}|@[A-Za-z][A-Za-z0-9_]{4,})$")


class NotifyError(Exception):
    """Сообщение не отправлено. Текст не содержит токен."""


def chat_id_error(value: str) -> Optional[str]:
    """None, если значение допустимо (пустое значение означает «без уведомлений»)."""
    value = value.strip()
    if not value or CHAT_ID_RE.match(value):
        return None
    return "Chat ID: число (например, -1001234567890) или @имя_канала"


def _redact(text: str, token: str) -> str:
    return text.replace(token, "***") if token else text


def _error_from_http(exc: urllib.error.HTTPError) -> str:
    description = ""
    try:
        description = str(json.loads(exc.read().decode("utf-8", "replace")).get("description", ""))
    except (ValueError, AttributeError, OSError):
        pass
    if exc.code == 401:
        return "Telegram не принял токен бота (проверьте токен в настройках программы)"
    if exc.code == 400 and "chat" in description.lower():
        return "Telegram не нашёл чат: проверьте chat ID и добавьте бота в чат"
    if exc.code == 403:
        return "Бот не может писать в этот чат (добавьте бота и дайте право отправлять сообщения)"
    return f"Telegram отклонил сообщение (код {exc.code}{': ' + description if description else ''})"


def send_telegram(chat_id: str, text: str) -> None:
    """Отправляет текст в чат. Бросает NotifyError с понятным сообщением."""
    token = secrets_store.get_secret(secrets_store.BOT_TOKEN)
    if not token:
        raise NotifyError("Токен бота не сохранён (Настройки программы → Токен бота)")
    chat_id = chat_id.strip()
    if not chat_id or chat_id_error(chat_id):
        raise NotifyError("Укажите корректный chat ID")
    data = urllib.parse.urlencode({
        "chat_id": chat_id,
        "text": text[:MAX_TEXT],
        "disable_web_page_preview": "true",
    }).encode("utf-8")
    request = urllib.request.Request(API_URL.format(token=token), data=data, method="POST")
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as response:
            payload = json.loads(response.read().decode("utf-8", "replace") or "{}")
    except urllib.error.HTTPError as exc:
        raise NotifyError(_redact(_error_from_http(exc), token)) from None
    except (urllib.error.URLError, OSError, ValueError) as exc:
        reason = getattr(exc, "reason", None) or type(exc).__name__
        raise NotifyError(_redact(f"нет связи с Telegram: {reason}", token)) from None
    if not payload.get("ok"):
        raise NotifyError(_redact(str(payload.get("description") or "Telegram отклонил сообщение"), token))


def configured(chat_id: str) -> bool:
    return bool(chat_id.strip()) and secrets_store.has_secret(secrets_store.BOT_TOKEN)


def notify_backup_result(chat_id: str, kind_label: str, ok: bool, message: str) -> None:
    """Сообщение об итоге бэкапа. Без chat ID ничего не делает; ошибки только журналируются."""
    if not chat_id.strip():
        return
    head = "Бэкап создан" if ok else "Бэкап не создан"
    text = f"{head}: {kind_label}\n{message}".strip()
    try:
        send_telegram(chat_id, text)
    except NotifyError as exc:
        log.warning("Уведомление о бэкапе в Telegram не отправлено: %s", exc)
    except Exception as exc:  # непредвиденная ошибка не должна сорвать бэкап; трассировку не пишем (в URL токен)
        log.warning("Уведомление о бэкапе в Telegram не отправлено: %s", type(exc).__name__)


def send_test(chat_id: str) -> None:
    send_telegram(chat_id, "Проверка: уведомления о бэкапах Легенды Пармы настроены.")
