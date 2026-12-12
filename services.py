"""Бизнес-логика: сессия и права, проверка данных, аудит, импорт и экспорт файлов, GPX."""
from __future__ import annotations

import base64
import binascii
import os
import csv
import hashlib
import io
import json
import logging
import time
import math
import re
import shutil
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from datetime import date, datetime
from pathlib import Path
from typing import Any, Optional

import bcrypt

from config import REGIONS
from localization import tr, tr_fmt
from security import generate_secret, matching_step, protect_secret, unprotect_secret
from connection import (
    AuditRepo,
    CHANGE_APPLIED,
    CHANGE_CONFLICT,
    CHANGE_FAILED,
    ChangeQueueRepo,
    ConnectionUnavailable,
    DatabaseError,
    IntegrityViolation,
    ImportPermissionError,
    ImportRepo,
    mysql_transaction,
    PointRepo,
    ReserveRepo,
    ReviewRepo,
    RouteRepo,
    TourRepo,
    UserRepo,
    delete_setting,
    get_setting,
    set_setting,
)

ROLE_GUEST = "Гость"
ROLE_USER = "Пользователь"
ROLE_ADMIN = "Администратор"
ROUTE_TYPES = ("Пеший", "Водный", "Горный")
TOUR_STATUS_PLANNED = "Запланирован"
TOUR_STATUS_IN_PROGRESS = "В процессе"
TOUR_STATUS_COMPLETED = "Завершён"
TOUR_STATUS_CANCELLED = "Отменён"
TOUR_STATUS_TRANSITIONS = {
    TOUR_STATUS_PLANNED: frozenset((TOUR_STATUS_IN_PROGRESS, TOUR_STATUS_CANCELLED)),
    TOUR_STATUS_IN_PROGRESS: frozenset((TOUR_STATUS_COMPLETED, TOUR_STATUS_CANCELLED)),
    TOUR_STATUS_COMPLETED: frozenset(),
    TOUR_STATUS_CANCELLED: frozenset(),
}

LOGIN_PATTERN = re.compile(r"[A-Za-z0-9_]{3,50}")


class ServiceError(Exception):
    pass


class ValidationError(ServiceError):
    """Ошибки проверки данных: поле формы -> сообщение."""

    def __init__(self, errors: dict[str, str]):
        super().__init__("; ".join(errors.values()))
        self.errors = errors


class PermissionDenied(ServiceError):
    pass


class FileAccessError(ServiceError):
    pass


@dataclass
class Session:
    user_id: Optional[int]
    login: str
    name: str
    role: str
    is_guest: bool = False

    @property
    def is_admin(self) -> bool:
        return self.role == ROLE_ADMIN

    def can_edit_route(self, author_id: int) -> bool:
        if self.is_guest:
            return False
        return self.is_admin or self.user_id == author_id


@dataclass
class LoginChallenge:
    session: Session
    totp_enabled: bool


_session: Optional[Session] = None


def get_session() -> Optional[Session]:
    return _session


def set_session(session: Optional[Session]) -> None:
    global _session
    _session = session


def guest_session() -> Session:
    session = Session(None, "guest", ROLE_GUEST, ROLE_GUEST, True)
    set_session(session)
    return session


def require_user(session: Optional[Session]) -> Session:
    if session is None or session.is_guest:
        raise PermissionDenied("Действие доступно только после входа в систему")
    return session


def require_admin(session: Optional[Session]) -> Session:
    session = require_user(session)
    if not session.is_admin:
        raise PermissionDenied("Действие доступно только администратору")
    return session


def hash_password(password: str) -> str:
    encoded = password.encode("utf-8")
    if len(encoded) > 72:
        encoded = b"sha256$" + base64.b64encode(hashlib.sha256(encoded).digest())
    return bcrypt.hashpw(encoded, bcrypt.gensalt(rounds=12)).decode("utf-8")


def check_password(password: str, password_hash: str) -> bool:
    encoded = password.encode("utf-8")
    try:
        stored_hash = password_hash.encode("utf-8")
        if len(encoded) > 72:
            prehashed = b"sha256$" + base64.b64encode(hashlib.sha256(encoded).digest())
            if bcrypt.checkpw(prehashed, stored_hash):
                return True
            return bcrypt.checkpw(encoded[:72], stored_hash)
        return bcrypt.checkpw(encoded, stored_hash)
    except ValueError:
        return False


def validate_registration(login: str, name: str, password: str, password2: str) -> dict[str, str]:
    errors: dict[str, str] = {}
    if not LOGIN_PATTERN.fullmatch(login):
        errors["login"] = "Логин: 3–50 символов, латиница, цифры и «_»"
    if not name.strip():
        errors["name"] = "Укажите имя"
    elif len(name.strip()) > 100:
        errors["name"] = "Имя не длиннее 100 символов"
    if not valid_password(password):
        errors["password"] = "Пароль: не менее 8 символов, буквы и цифры"
    if password != password2:
        errors["password2"] = "Пароль и подтверждение не совпадают"
    return errors


def valid_password(password: str) -> bool:
    return (
        len(password) >= 8
        and bool(re.search(r"[A-Za-zА-Яа-яЁё]", password))
        and bool(re.search(r"\d", password))
    )


def register_user(login: str, name: str, password: str, password2: str) -> None:
    errors = validate_registration(login, name, password, password2)
    if errors:
        raise ValidationError(errors)
    if UserRepo.login_exists(login):
        raise ValidationError({"login": "Логин уже занят"})
    try:
        user_id = UserRepo.create(login, name.strip(), hash_password(password), ROLE_USER)
    except IntegrityViolation:
        if UserRepo.login_exists(login):
            raise ValidationError({"login": "Логин уже занят"})
        raise
    AuditRepo.log("Регистрация", "Успех", user_id, login)


def reset_user_password(session: Optional[Session], user: dict, password: str) -> None:
    session = require_admin(session)
    if not valid_password(password):
        raise ValidationError({"password": "Пароль: не менее 8 символов, буквы и цифры"})
    UserRepo.set_password_hash(user["id"], hash_password(password))
    AuditRepo.log("Сброс пароля", "Успех", session.user_id, user["login"])


def change_user_name(session: Optional[Session], user: dict, name: str) -> None:
    session = require_admin(session)
    normalized = name.strip()
    if not normalized:
        raise ValidationError({"name": "Укажите имя пользователя"})
    if len(normalized) > 100:
        raise ValidationError({"name": "Имя не длиннее 100 символов"})
    UserRepo.set_name(user["id"], normalized)
    AuditRepo.log("Изменение имени", "Успех", session.user_id, user["login"])


def _lock_message(seconds: int) -> str:
    minutes = max(1, math.ceil(seconds / 60))
    return tr("Вход заблокирован из-за неудачных попыток. Повторите через {minutes} мин.").format(
        minutes=minutes
    )


def authenticate(login: str, password: str) -> LoginChallenge:
    login = login.strip()
    if not login or not password:
        raise ServiceError("Введите логин и пароль")
    remaining = AuditRepo.login_lock_remaining(login)
    if remaining:
        raise ServiceError(_lock_message(remaining))

    user = UserRepo.find_by_login(login)
    if user is None or not check_password(password, user["password_hash"]):
        AuditRepo.log("Вход", "Ошибка", user["id"] if user else None, login, "Неверные данные")
        remaining = AuditRepo.login_lock_remaining(login)
        if remaining:
            raise ServiceError(_lock_message(remaining))
        raise ServiceError("Неверный логин или пароль")
    if user["is_blocked"]:
        AuditRepo.log("Вход", "Ошибка", user["id"], login, "Учётная запись заблокирована")
        raise ServiceError("Учётная запись заблокирована администратором")

    session = Session(user["id"], user["login"], user["name"], user["role"], False)
    return LoginChallenge(session, bool(user["totp_enabled"]))


def new_totp_secret() -> str:
    return generate_secret()


def _totp_failure(session: Session, details: str = "Неверный код двухфакторной аутентификации") -> None:
    AuditRepo.log("Вход", "Ошибка", session.user_id, session.login, details)
    remaining = AuditRepo.login_lock_remaining(session.login)
    if remaining:
        raise ServiceError(_lock_message(remaining))
    raise ServiceError("Неверный код из приложения-аутентификатора")


def complete_two_factor_login(
    challenge: LoginChallenge, code: str, enrollment_secret: Optional[str] = None
) -> Session:
    pending = challenge.session
    remaining = AuditRepo.login_lock_remaining(pending.login)
    if remaining:
        raise ServiceError(_lock_message(remaining))

    record = UserRepo.get_totp(pending.user_id)
    if not record:
        AuditRepo.log("Вход", "Ошибка", pending.user_id, pending.login, "Учётная запись не найдена")
        raise ServiceError("Учётная запись не найдена")
    session = Session(record["id"], record["login"], record["name"], record["role"], False)
    if record["is_blocked"]:
        AuditRepo.log("Вход", "Ошибка", session.user_id, session.login, "Учётная запись заблокирована")
        raise ServiceError("Учётная запись заблокирована администратором")
    if bool(record["totp_enabled"]) != challenge.totp_enabled:
        AuditRepo.log("Вход", "Ошибка", session.user_id, session.login, "Изменились настройки 2FA")
        raise ServiceError("Настройки безопасности изменились. Войдите снова.")

    if challenge.totp_enabled:
        if not record["totp_secret"]:
            raise ServiceError("Двухфакторная защита была сброшена. Войдите снова.")
        try:
            secret = unprotect_secret(record["totp_secret"])
        except (OSError, RuntimeError, ValueError) as exc:
            AuditRepo.log(
                "Вход", "Ошибка", session.user_id, session.login,
                "Не удалось расшифровать секрет 2FA",
            )
            raise ServiceError(
                "Не удалось расшифровать секрет 2FA. Администратор должен сбросить 2FA."
            ) from exc
        step = matching_step(secret, code)
        last_step = record["totp_last_step"]
        if step is None or (last_step is not None and step <= int(last_step)):
            _totp_failure(session)
        if not UserRepo.consume_totp_step(session.user_id, step):
            _totp_failure(session)
    else:
        if not enrollment_secret:
            raise ServiceError("Сначала подключите приложение-аутентификатор")
        step = matching_step(enrollment_secret, code)
        if step is None:
            _totp_failure(session)
        UserRepo.enable_totp(session.user_id, protect_secret(enrollment_secret), step)
        AuditRepo.log("Подключение 2FA", "Успех", session.user_id, session.login)

    set_session(session)
    AuditRepo.log("Вход", "Успех", session.user_id, session.login)
    return session


def reset_user_totp(session: Optional[Session], user: dict) -> None:
    session = require_admin(session)
    UserRepo.reset_totp(user["id"])
    AuditRepo.log("Сброс 2FA", "Успех", session.user_id, user["login"])


REMEMBER_DEVICE_KEY = "remember_device"


def _device_id() -> str:
    """Случайный идентификатор установки: хранится в каталоге настроек пользователя, одинаков на всех ОС."""
    import secrets

    from config import user_config_path

    path = user_config_path() / "device_id"
    try:
        value = path.read_text(encoding="utf-8").strip()
    except OSError:
        value = ""
    if len(value) >= 32:
        return value
    value = secrets.token_hex(16)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(value, encoding="utf-8")
    try:
        os.chmod(path, 0o600)
    except OSError:
        pass
    return value


def device_fingerprint() -> str:
    """Отпечаток установки и пользователя ОС: при переносе файлов на другой компьютер не совпадает."""
    import getpass
    import hashlib

    parts = [_device_id()]
    try:
        parts.append(getpass.getuser())
    except (KeyError, OSError):
        parts.append("")
    return hashlib.sha256("|".join(parts).encode("utf-8")).hexdigest()


def _clear_remembered() -> None:
    delete_setting("remember_login")
    delete_setting("remember_password")
    delete_setting(REMEMBER_DEVICE_KEY)


def _reset_if_foreign_device() -> None:
    """Сохранённый вход работает только на том устройстве, где он был сохранён."""
    if not get_setting("remember_login", ""):
        return
    if get_setting(REMEMBER_DEVICE_KEY, "") != device_fingerprint():
        _clear_remembered()


def remembered_login() -> str:
    _reset_if_foreign_device()
    return get_setting("remember_login", "")


def remember_login(login: Optional[str]) -> None:
    if login:
        set_setting("remember_login", login)
        set_setting(REMEMBER_DEVICE_KEY, device_fingerprint())
    else:
        _clear_remembered()


def remembered_credentials() -> tuple[str, str]:
    """Возвращает сохранённые для входа данные; пароль хранится только в зашифрованном виде (security.py)."""
    _reset_if_foreign_device()
    login = get_setting("remember_login", "")
    protected_password = get_setting("remember_password", "")
    if not login or not protected_password:
        return login, ""
    try:
        password = unprotect_secret(protected_password)
    except (binascii.Error, OSError, RuntimeError, ValueError):
        delete_setting("remember_password")
        return login, ""
    return login, password


def remember_credentials(login: Optional[str], password: Optional[str]) -> None:
    if login:
        set_setting("remember_login", login)
        set_setting(REMEMBER_DEVICE_KEY, device_fingerprint())
    else:
        delete_setting("remember_login")
        delete_setting(REMEMBER_DEVICE_KEY)
    if login and password:
        try:
            set_setting("remember_password", protect_secret(password))
        except (OSError, RuntimeError, ValueError):
            delete_setting("remember_password")
    else:
        delete_setting("remember_password")


def remembered_user_login() -> Optional[Session]:
    """Автоматически восстанавливает сессию обычного пользователя по сохранённым credentials."""
    login, password = remembered_credentials()
    if not login or not password:
        return None
    try:
        challenge = authenticate(login, password)
    except DatabaseError:
        return None
    except ServiceError:
        remember_credentials(None, None)
        return None
    if challenge.session.role != ROLE_USER or challenge.session.is_guest:
        remember_credentials(None, None)
        return None
    session = challenge.session
    set_session(session)
    AuditRepo.log("Вход", "Успех", session.user_id, session.login, "Автоматический вход")
    return session


def _clean(value: Optional[str]) -> str:
    return (value or "").strip()


def validate_route(data: dict) -> dict[str, str]:
    errors: dict[str, str] = {}
    if not _clean(data.get("name")):
        errors["name"] = "Название обязательно"
    elif len(data["name"].strip()) > 150:
        errors["name"] = "Название не длиннее 150 символов"
    if data.get("route_type") not in ROUTE_TYPES:
        errors["route_type"] = "Выберите тип маршрута"
    if (data.get("region") or "").strip() not in REGIONS:
        errors["region"] = tr("Допустимый регион: {regions}").format(
            regions=", ".join(tr(region) for region in REGIONS)
        )
    if not data.get("distance_km") or data["distance_km"] <= 0:
        errors["distance_km"] = "Протяжённость должна быть больше 0"
    elif data["distance_km"] > 999999.99:
        errors["distance_km"] = "Протяжённость не больше 999999,99 км"
    if not data.get("duration_h") or data["duration_h"] <= 0:
        errors["duration_h"] = "Время должно быть больше 0"
    elif data["duration_h"] > 9999.99:
        errors["duration_h"] = "Время не больше 9999,99 ч"
    return errors


def validate_point(point: dict) -> dict[str, str]:
    errors: dict[str, str] = {}
    if not _clean(point.get("name")):
        errors["point_name"] = "Укажите название точки"
    if not -90 <= point.get("latitude", 0) <= 90:
        errors["point_lat"] = "Широта должна быть от −90 до 90"
    if not -180 <= point.get("longitude", 0) <= 180:
        errors["point_lon"] = "Долгота должна быть от −180 до 180"
    if point.get("altitude_m", 0) < 0:
        errors["point_alt"] = "Высота не может быть отрицательной"
    if not point.get("reserve_id"):
        errors["point_reserve"] = "Выберите заповедник"
    return errors


log = logging.getLogger("legends_parma")

CHANGE_ROUTE_SAVE = "route_save"
CHANGE_ROUTE_DELETE = "route_delete"
CHANGE_REVIEW_SAVE = "review_save"
CHANGE_TOUR_SAVE = "tour_save"


def save_route(
    session: Optional[Session], route_id: Optional[int], data: dict, points: list[dict],
    removed_point_ids: tuple = (),
) -> Optional[int]:
    """Сохраняет маршрут. Возвращает id; None означает, что MySQL недоступен и изменение поставлено в офлайн-очередь."""
    session = require_user(session)
    errors = validate_route(data)
    for point in points:
        errors.update(validate_point(point))
    if errors:
        raise ValidationError(errors)
    clean = {
        "name": data["name"].strip(),
        "description": _clean(data.get("description")),
        "route_type": data["route_type"],
        "distance_km": round(float(data["distance_km"]), 2),
        "duration_h": round(float(data["duration_h"]), 2),
        "region": data["region"].strip(),
    }
    try:
        if route_id is not None:
            route = RouteRepo.get(route_id)
            if route is None or route["is_deleted"]:
                raise ServiceError("Маршрут не найден")
            if not session.can_edit_route(route["user_account_id"]):
                raise PermissionDenied("Изменять маршрут может его автор или администратор")
        saved_id = RouteRepo.save(route_id, clean, points, session.user_id, tuple(removed_point_ids))
    except ConnectionUnavailable:
        ChangeQueueRepo.add(CHANGE_ROUTE_SAVE, {
            "route_id": route_id, "data": clean, "points": points,
            "removed_point_ids": list(removed_point_ids),
            "user_id": session.user_id, "role": session.role,
        }, time.time())
        return None
    action = "Изменение маршрута" if route_id else "Создание маршрута"
    AuditRepo.log(action, "Успех", session.user_id, clean["name"], f"id={saved_id}")
    return saved_id


def delete_route(session: Optional[Session], route: dict) -> bool:
    """Перемещает маршрут в корзину. True — выполнено на сервере; False — поставлено в офлайн-очередь."""
    session = require_user(session)
    if not session.can_edit_route(route["user_account_id"]):
        raise PermissionDenied("Удалять маршрут может его автор или администратор")
    try:
        RouteRepo.soft_delete(route["id"])
    except ConnectionUnavailable:
        ChangeQueueRepo.add(CHANGE_ROUTE_DELETE, {
            "route_id": route["id"], "name": route["name"],
            "author_id": route["user_account_id"],
            "user_id": session.user_id, "role": session.role,
        }, time.time())
        return False
    AuditRepo.log("Удаление маршрута", "Успех", session.user_id, route["name"], f"id={route['id']}")
    return True


def _queued_author(payload: dict) -> Session:
    """Сессия автора на момент изменения: нужна для проверки прав при отправке из очереди."""
    return Session(user_id=payload["user_id"], login="", name="", role=payload["role"])


def _apply_route_save(payload: dict, queued_at: float) -> tuple[str, str]:
    author = _queued_author(payload)
    route_id = payload["route_id"]
    with mysql_transaction():
        if route_id is not None:
            current = RouteRepo.version(route_id, for_update=True)
            if current is None or current["is_deleted"]:
                return CHANGE_CONFLICT, "Маршрут удалён на сервере"
            if current["version"] > queued_at:
                return CHANGE_CONFLICT, "На сервере есть более поздняя версия маршрута"
            route = RouteRepo.get(route_id)
            if not author.can_edit_route(route["user_account_id"]):
                return CHANGE_FAILED, "Нет прав на изменение маршрута"
        saved_id = RouteRepo.save(
            route_id, payload["data"], payload["points"], payload["user_id"],
            tuple(payload["removed_point_ids"]),
        )
        action = "Изменение маршрута" if route_id else "Создание маршрута"
        AuditRepo.log(f"{action} (из очереди)", "Успех", payload["user_id"],
                      payload["data"]["name"], f"id={saved_id}")
    return CHANGE_APPLIED, ""


def _apply_route_delete(payload: dict, queued_at: float) -> tuple[str, str]:
    author = _queued_author(payload)
    route_id = payload["route_id"]
    with mysql_transaction():
        current = RouteRepo.version(route_id, for_update=True)
        if current is None:
            return CHANGE_CONFLICT, "Маршрут не найден на сервере"
        if current["is_deleted"]:
            return CHANGE_APPLIED, "Маршрут уже в корзине"
        if current["version"] > queued_at:
            return CHANGE_CONFLICT, "На сервере есть более поздняя версия маршрута"
        if not author.can_edit_route(payload["author_id"]):
            return CHANGE_FAILED, "Нет прав на удаление маршрута"
        RouteRepo.soft_delete(route_id)
        AuditRepo.log("Удаление маршрута (из очереди)", "Успех", payload["user_id"],
                      payload["name"], f"id={route_id}")
    return CHANGE_APPLIED, ""


def _apply_review_save(payload: dict, queued_at: float) -> tuple[str, str]:
    route_id = payload["route_id"]
    user_id = payload["user_id"]
    with mysql_transaction():
        route = RouteRepo.version(route_id, for_update=True)
        if route is None or route["is_deleted"]:
            return CHANGE_CONFLICT, "Маршрут удалён на сервере"
        existing = ReviewRepo.version_for_user(route_id, user_id, for_update=True)
        if existing is not None and existing["version"] > queued_at:
            return CHANGE_CONFLICT, "На сервере есть более поздний отзыв"
        if existing is not None:
            ReviewRepo.update(existing["id"], payload["rating"], payload["text"])
        else:
            ReviewRepo.create(route_id, user_id, payload["rating"], payload["text"])
        AuditRepo.log(
            "Изменение отзыва (из очереди)" if existing is not None else "Создание отзыва (из очереди)",
            "Успех", user_id, f"route_id={route_id}", f"Оценка: {payload['rating']}",
        )
    return CHANGE_APPLIED, ""


def _apply_tour_save(payload: dict, queued_at: float) -> tuple[str, str]:
    author = _queued_author(payload)
    tour_id = payload["tour_id"]
    start = date.fromisoformat(payload["start"])
    end = date.fromisoformat(payload["end"])
    with mysql_transaction():
        statuses = {status["id"]: status["name"] for status in TourRepo.statuses()}
        target_status = statuses.get(payload["status_id"])
        if target_status is None:
            return CHANGE_FAILED, "Статус тура не найден"
        if tour_id is not None:
            current = TourRepo.version(tour_id, for_update=True)
            if current is None:
                return CHANGE_CONFLICT, "Тур не найден на сервере"
            if current["version"] > queued_at:
                return CHANGE_CONFLICT, "На сервере есть более поздняя версия тура"
            if not can_edit_tour(author, current):
                return CHANGE_FAILED, "Нет прав на изменение тура"
            validate_tour_status_transition(statuses.get(current["tour_status_id"]), target_status)
        else:
            validate_tour_status_transition(None, target_status)
        saved_id = TourRepo.save(tour_id, payload["name"], start, end, payload["status_id"],
                                 payload["user_id"], payload["route_ids"])
        AuditRepo.log(
            "Изменение тура (из очереди)" if tour_id is not None else "Планирование тура (из очереди)",
            "Успех", payload["user_id"], payload["name"], f"id={saved_id}",
        )
    return CHANGE_APPLIED, ""


def _apply_queued_change(item: dict) -> tuple[str, str]:
    payload = json.loads(item["payload"])
    queued_at = float(item["queued_at"])
    if item["op"] == CHANGE_ROUTE_SAVE:
        return _apply_route_save(payload, queued_at)
    if item["op"] == CHANGE_ROUTE_DELETE:
        return _apply_route_delete(payload, queued_at)
    if item["op"] == CHANGE_REVIEW_SAVE:
        return _apply_review_save(payload, queued_at)
    if item["op"] == CHANGE_TOUR_SAVE:
        return _apply_tour_save(payload, queued_at)
    return CHANGE_FAILED, "Неизвестная операция в очереди"


def flush_change_queue() -> dict[str, int]:
    """Отправляет офлайн-очередь на сервер по правилу «последняя запись побеждает».

    Изменение применяется, если маршрут на сервере не менялся после момента изменения на этом компьютере
    (сравнение по часам этого компьютера и сервера). Иначе сервер считается более новым:
    изменение получает статус «Конфликт» и не применяется. Ошибка прав или данных — статус «Ошибка».
    Очередь обрабатывается по порядку; при недоступности MySQL обработка останавливается.

    Возвращает счётчики: applied, conflicts, failed, pending (остались в очереди).
    """
    counts = {"applied": 0, "conflicts": 0, "failed": 0, "pending": 0}
    items = ChangeQueueRepo.pending()
    status_keys = {CHANGE_APPLIED: "applied", CHANGE_CONFLICT: "conflicts", CHANGE_FAILED: "failed"}
    for position, item in enumerate(items):
        try:
            status, message = _apply_queued_change(item)
        except ConnectionUnavailable:
            counts["pending"] = len(items) - position
            break
        except (ServiceError, DatabaseError) as exc:
            status, message = CHANGE_FAILED, str(exc)
        except Exception:  # непредвиденная ошибка не должна останавливать очередь
            log.exception("Ошибка при отправке изменения из очереди")
            status, message = CHANGE_FAILED, "Непредвиденная ошибка при отправке"
        ChangeQueueRepo.set_status(item["id"], status, message or None)
        counts[status_keys[status]] += 1
    return counts


def restore_route(session: Optional[Session], route: dict) -> None:
    session = require_admin(session)
    RouteRepo.restore(route["id"])
    AuditRepo.log(
        "Восстановление маршрута", "Успех", session.user_id, route["name"], f"id={route['id']}"
    )


def purge_trash() -> int:
    count = RouteRepo.purge_expired()
    if count:
        AuditRepo.log("Очистка корзины", "Успех", None, "route", f"Удалено окончательно: {count}")
    return count


def save_review(
    session: Optional[Session], route_id: int, rating: int, text: str
) -> Optional[bool]:
    """Сохраняет отзыв.

    Возвращает True, если изменён ранее оставленный отзыв; False — опубликован новый;
    None — MySQL недоступен, отзыв поставлен в офлайн-очередь.
    """
    session = require_user(session)
    errors: dict[str, str] = {}
    if not 1 <= rating <= 5:
        errors["rating"] = "Оценка должна быть от 1 до 5"
    if not _clean(text):
        errors["text"] = "Введите текст отзыва"
    elif len(text.strip()) > 2000:
        errors["text"] = "Отзыв не длиннее 2000 символов"
    if errors:
        raise ValidationError(errors)
    clean_text = text.strip()
    try:
        route = RouteRepo.get(route_id)
        if route is None or route["is_deleted"]:
            raise ValidationError({"route": "Маршрут не найден или удалён"})
        existing = ReviewRepo.get_user_review(route_id, session.user_id)
        if existing:
            ReviewRepo.update(existing["id"], rating, clean_text)
        else:
            ReviewRepo.create(route_id, session.user_id, rating, clean_text)
    except ConnectionUnavailable:
        ChangeQueueRepo.add(CHANGE_REVIEW_SAVE, {
            "route_id": route_id, "user_id": session.user_id, "role": session.role,
            "rating": rating, "text": clean_text,
        }, time.time())
        return None
    AuditRepo.log(
        "Изменение отзыва" if existing else "Создание отзыва",
        "Успех", session.user_id, f"route_id={route_id}", f"Оценка: {rating}",
    )
    return existing is not None


def validate_tour(name: str, start: date, end: date, status_id: Any, route_ids: list[int]) -> dict[str, str]:
    errors: dict[str, str] = {}
    if not _clean(name):
        errors["name"] = "Укажите название тура"
    elif len(name.strip()) > 150:
        errors["name"] = "Название не длиннее 150 символов"
    if end < start:
        errors["end"] = "Дата окончания не может быть раньше даты начала"
    if not status_id:
        errors["status"] = "Выберите статус"
    if not route_ids:
        errors["routes"] = "Выберите хотя бы один маршрут"
    return errors


def can_edit_tour(session: Optional[Session], tour: dict) -> bool:
    if session is None or session.is_guest:
        return False
    return session.is_admin or session.user_id == tour["user_account_id"]


def validate_tour_status_transition(current: Optional[str], target: str) -> None:
    """Проверяет переход тура по конечному набору состояний."""
    if current is None:
        if target != TOUR_STATUS_PLANNED:
            raise ServiceError("Новый тур должен иметь статус «Запланирован»")
        return
    if current == target:
        return
    allowed = TOUR_STATUS_TRANSITIONS.get(current, frozenset())
    if target not in allowed:
        raise ServiceError(
            tr("Недопустимый переход статуса тура: «{current}» → «{target}»").format(
                current=tr(current), target=tr(target)
            )
        )


def available_tour_statuses(current: str) -> frozenset[str]:
    return frozenset((current, *TOUR_STATUS_TRANSITIONS.get(current, ())))


def save_tour(
    session: Optional[Session],
    tour_id: Optional[int],
    name: str,
    start: date,
    end: date,
    status_id: Any,
    route_ids: list[int],
) -> Optional[int]:
    """Сохраняет тур; возвращает id. None — MySQL недоступен, тур поставлен в офлайн-очередь."""
    session = require_user(session)
    errors = validate_tour(name, start, end, status_id, route_ids)
    if errors:
        raise ValidationError(errors)
    try:
        if tour_id is not None:
            tour = TourRepo.get(tour_id)
            if tour is None:
                raise ServiceError("Тур не найден")
            if not can_edit_tour(session, tour):
                raise PermissionDenied("Изменять тур может его организатор или администратор")
            statuses = {status["id"]: status["name"] for status in TourRepo.statuses()}
            target_status = statuses.get(status_id)
            if target_status is None:
                raise ServiceError("Статус тура не найден")
            validate_tour_status_transition(tour["status"], target_status)
        else:
            statuses = {status["id"]: status["name"] for status in TourRepo.statuses()}
            target_status = statuses.get(status_id)
            if target_status is None:
                raise ServiceError("Статус тура не найден")
            validate_tour_status_transition(None, target_status)
        saved_id = TourRepo.save(tour_id, name.strip(), start, end, status_id, session.user_id, route_ids)
    except ConnectionUnavailable:
        ChangeQueueRepo.add(CHANGE_TOUR_SAVE, {
            "tour_id": tour_id, "name": name.strip(), "start": start, "end": end,
            "status_id": status_id, "route_ids": list(route_ids),
            "user_id": session.user_id, "role": session.role,
        }, time.time())
        return None
    AuditRepo.log(
        "Изменение тура" if tour_id else "Планирование тура",
        "Успех", session.user_id, name.strip(), f"id={saved_id}",
    )
    return saved_id


def change_tour_status(session: Optional[Session], tour: dict, status_id: int, status_name: str) -> None:
    session = require_user(session)
    if not can_edit_tour(session, tour):
        raise PermissionDenied("Менять статус тура может его организатор или администратор")
    validate_tour_status_transition(tour["status"], status_name)
    TourRepo.set_status(tour["id"], status_id)
    AuditRepo.log(
        "Изменение статуса тура", "Успех", session.user_id, tour["name"], f"Статус: {status_name}"
    )


def delete_tour(session: Optional[Session], tour: dict) -> None:
    session = require_user(session)
    if not can_edit_tour(session, tour):
        raise PermissionDenied("Удалять тур может его организатор или администратор")
    TourRepo.delete(tour["id"])
    AuditRepo.log(
        "Удаление тура", "Успех", session.user_id, tour["name"], f"id={tour['id']}"
    )


def change_user_role(session: Optional[Session], user: dict, role: str) -> None:
    session = require_admin(session)
    if role not in (ROLE_USER, ROLE_ADMIN):
        raise ServiceError("Недопустимая роль")
    if user["id"] == session.user_id:
        raise ServiceError("Нельзя изменить собственную роль")
    UserRepo.set_role(user["id"], role)
    AuditRepo.log("Изменение роли", "Успех", session.user_id, user["login"], f"Новая роль: {role}")


def set_user_blocked(session: Optional[Session], user: dict, blocked: bool) -> None:
    session = require_admin(session)
    if user["id"] == session.user_id:
        raise ServiceError("Нельзя заблокировать собственную учётную запись")
    UserRepo.set_blocked(user["id"], blocked)
    AuditRepo.log(
        "Блокировка пользователя" if blocked else "Разблокировка пользователя",
        "Успех", session.user_id, user["login"],
    )


def delete_user(session: Optional[Session], user: dict) -> None:
    """Физически удаляет учётную запись, если на неё не ссылаются маршруты, туры или отзывы."""
    session = require_admin(session)
    if user["id"] == session.user_id:
        raise ServiceError("Нельзя удалить собственную учётную запись")
    counts = UserRepo.dependency_counts(user["id"])
    busy = [title for key, title in (("routes", "маршруты"), ("tours", "туры"), ("reviews", "отзывы"))
            if counts.get(key)]
    if busy:
        raise ServiceError(
            tr_fmt("Нельзя удалить пользователя: за ним числятся {records}. Заблокируйте учётную запись вместо удаления.",
                   records=", ".join(busy))
        )
    UserRepo.delete(user["id"])
    AuditRepo.log("Удаление пользователя", "Успех", session.user_id, user["login"])


def _gpx_number(value: Any) -> str:
    return format(float(value), "f").rstrip("0").rstrip(".") or "0"


def build_gpx(route: dict, points: list[dict], waypoints: bool = True, elevations: bool = True) -> bytes:
    if not points:
        raise ServiceError("У маршрута нет точек: экспорт в GPX невозможен")
    gpx = ET.Element(
        "gpx", {"version": "1.1", "creator": "Легенды Пармы",
                "xmlns": "http://www.topografix.com/GPX/1/1"}
    )

    def add_point(parent: ET.Element, tag: str, point: dict) -> None:
        element = ET.SubElement(
            parent, tag,
            {"lat": _gpx_number(point["latitude"]), "lon": _gpx_number(point["longitude"])},
        )
        if elevations:
            ET.SubElement(element, "ele").text = _gpx_number(point["altitude_m"])
        ET.SubElement(element, "name").text = point["name"]

    if waypoints:
        for point in points:
            add_point(gpx, "wpt", point)
    track = ET.SubElement(gpx, "trk")
    ET.SubElement(track, "name").text = route["name"]
    segment = ET.SubElement(track, "trkseg")
    for point in points:
        add_point(segment, "trkpt", point)
    ET.indent(gpx)
    return ET.tostring(gpx, encoding="utf-8", xml_declaration=True)


def write_file(path: str, data: bytes) -> None:
    target = Path(path)
    try:
        free = shutil.disk_usage(target.parent).free
    except OSError as exc:
        raise FileAccessError("Нет доступа к выбранной папке") from exc
    if free < len(data):
        raise FileAccessError("Недостаточно места на диске")
    try:
        target.write_bytes(data)
    except OSError as exc:
        raise FileAccessError("Нет доступа к файлу или недостаточно места на диске") from exc


def export_gpx(
    session: Optional[Session], route: dict, points: list[dict], path: str,
    waypoints: bool, elevations: bool,
) -> None:
    session = require_user(session)
    write_file(path, build_gpx(route, points, waypoints, elevations))
    AuditRepo.log("Экспорт GPX", "Успех", session.user_id, route["name"], path)


DATASETS: dict[str, dict] = {
    "routes": {
        "title": "Маршруты",
        "columns": [
            ("name", "Название"), ("route_type", "Тип"), ("distance_km", "Протяжённость"),
            ("duration_h", "Время"), ("region", "Регион"), ("rating", "Рейтинг"),
        ],
    },
    "points": {
        "title": "Точки",
        "columns": [
            ("name", "Название"), ("latitude", "Широта"), ("longitude", "Долгота"),
            ("altitude_m", "Высота"), ("reserve", "Заповедник"), ("description", "Описание"),
        ],
    },
    "reserves": {
        "title": "Заповедники",
        "columns": [("name", "Название"), ("region", "Регион"), ("description", "Описание")],
    },
}
EXPORT_FORMATS = ("CSV", "Excel", "JSON", "PDF")
FORMAT_EXTENSIONS = {"CSV": ".csv", "Excel": ".xlsx", "JSON": ".json", "PDF": ".pdf"}
CSV_ENCODINGS = {
    "UTF-8 с BOM": "utf-8-sig",
    "UTF-8": "utf-8",
    "Windows-1251": "cp1251",
}
CSV_DELIMITERS = {"Точка с запятой": ";", "Запятая": ",", "Табуляция": "\t"}


def load_dataset(
    key: str, filters: Optional[dict] = None, selected_ids: Optional[list[int]] = None
) -> list[dict]:
    filters = filters or {}
    if key == "routes":
        rows = [
            {
                "id": r["id"],
                "name": r["name"], "route_type": r["route_type"],
                "distance_km": float(r["distance_km"]), "duration_h": float(r["duration_h"]),
                "region": r["region"],
                "rating": round(float(r["avg_rating"]), 1) if r["avg_rating"] else None,
            }
            for r in RouteRepo.list_for_export(
                search=filters.get("search", ""),
                route_type=filters.get("route_type", ""),
                region=filters.get("region", ""),
                show_deleted=filters.get("show_deleted", False)
            )
        ]
        if selected_ids is not None:
            selected = set(selected_ids)
            rows = [row for row in rows if row["id"] in selected]
        return rows
    if key == "points":
        return [
            {
                "name": p["name"], "latitude": float(p["latitude"]),
                "longitude": float(p["longitude"]), "altitude_m": float(p["altitude_m"]),
                "reserve": p["reserve"], "description": p["description"],
            }
            for p in PointRepo.list_all()
        ]
    if key == "reserves":
        return [
            {"name": r["name"], "region": r["region"], "description": r["description"]}
            for r in ReserveRepo.list_all()
        ]
    raise ServiceError("Неизвестный набор данных")


_FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")


def _csv_value(value: Any) -> str:
    """Значение для CSV. Текст, начинающийся с = + - @, экранируется апострофом,
    чтобы таблица-редактор не выполнила его как формулу."""
    if value is None:
        return ""
    if isinstance(value, float):
        return str(value).replace(".", ",")
    if isinstance(value, str) and value.startswith(_FORMULA_PREFIXES):
        return "'" + value
    return str(value)


def _set_cell(sheet, row: int, column: int, value: Any):
    """Записывает ячейку Excel. Текст с = + - @ сохраняется строкой, а не формулой."""
    cell = sheet.cell(row=row, column=column, value=value)
    if isinstance(value, str) and value.startswith(_FORMULA_PREFIXES):
        cell.data_type = "s"
    return cell


def _csv_bytes(
    columns: list[str],
    rows: list[dict],
    delimiter: str = ";",
    encoding: str = "utf-8-sig",
) -> bytes:
    if delimiter not in CSV_DELIMITERS.values():
        raise ServiceError("Неподдерживаемый разделитель CSV")
    if encoding not in CSV_ENCODINGS.values():
        raise ServiceError("Неподдерживаемая кодировка CSV")
    buffer = io.StringIO(newline="")
    writer = csv.writer(buffer, delimiter=delimiter, lineterminator="\r\n")
    writer.writerow(columns)
    for row in rows:
        writer.writerow([_csv_value(row.get(c)) for c in columns])
    try:
        return buffer.getvalue().encode(encoding)
    except UnicodeEncodeError as exc:
        raise ServiceError(
            "В выбранной кодировке CSV нельзя сохранить один или несколько символов"
        ) from exc


def _excel_bytes(sheets: dict[str, tuple[list[str], list[dict]]]) -> bytes:
    """Экспорт в Excel с 3 листами: Данные, Аналитика, Статистика."""
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
    from openpyxl.utils import get_column_letter
    from collections import defaultdict

    workbook = Workbook()
    workbook.remove(workbook.active)

    # Стили
    header_font = Font(name='Arial', size=11, bold=True, color='FFFFFF')
    header_fill = PatternFill(start_color='2ECC71', end_color='2ECC71', fill_type='solid')
    title_font = Font(name='Arial', size=14, bold=True, color='2ECC71')
    header_align = Alignment(horizontal='center', vertical='center', wrap_text=True)
    cell_font = Font(name='Arial', size=10)
    cell_align = Alignment(vertical='center', wrap_text=True)
    center_align = Alignment(horizontal='center', vertical='center')
    thin_border = Border(
        left=Side(style='thin', color='CCCCCC'),
        right=Side(style='thin', color='CCCCCC'),
        top=Side(style='thin', color='CCCCCC'),
        bottom=Side(style='thin', color='CCCCCC'),
    )
    row_fill_1 = PatternFill(start_color='F0F4F0', end_color='F0F4F0', fill_type='solid')
    row_fill_2 = PatternFill(start_color='FFFFFF', end_color='FFFFFF', fill_type='solid')

    # Берём первый набор данных (обычно один)
    for dataset_title, (columns, rows) in sheets.items():
        # ═══════════════════════════════════════════════════════
        #  ЛИСТ 1: ДАННЫЕ
        # ═══════════════════════════════════════════════════════
        sheet_data = workbook.create_sheet('Данные')
        
        # Заголовок таблицы
        for col_idx, col_name in enumerate(columns, 1):
            cell = _set_cell(sheet_data, row=1, column=col_idx, value=col_name)
            cell.font = header_font
            cell.fill = header_fill
            cell.alignment = header_align
            cell.border = thin_border

        # Строки данных
        for row_idx, row in enumerate(rows, 2):
            fill = row_fill_1 if row_idx % 2 == 0 else row_fill_2
            for col_idx, col_name in enumerate(columns, 1):
                val = row.get(col_name)
                if hasattr(val, '__float__'):
                    val = float(val)
                cell = _set_cell(sheet_data, row=row_idx, column=col_idx, value=val)
                cell.font = cell_font
                cell.fill = fill
                cell.border = thin_border
                if isinstance(val, (int, float)):
                    cell.alignment = center_align
                    cell.number_format = '#,##0.##'
                else:
                    cell.alignment = cell_align

        # Авто-ширина колонок
        for col_idx, col_name in enumerate(columns, 1):
            max_len = len(str(col_name))
            for row in rows[:200]:
                val = row.get(col_name)
                if val is not None:
                    max_len = max(max_len, len(str(val)))
            sheet_data.column_dimensions[get_column_letter(col_idx)].width = min(max_len + 3, 50)

        sheet_data.freeze_panes = 'A2'
        if rows:
            sheet_data.auto_filter.ref = f"A1:{get_column_letter(len(columns))}{len(rows) + 1}"

        # ═══════════════════════════════════════════════════════
        #  ЛИСТ 2: АНАЛИТИКА
        # ═══════════════════════════════════════════════════════
        sheet_analytics = workbook.create_sheet('Аналитика')
        
        # Заголовок
        cell = _set_cell(sheet_analytics, row=1, column=1, value='АНАЛИТИКА ДАННЫХ')
        cell.font = title_font
        sheet_analytics.merge_cells('A1:D1')
        
        current_row = 3
        
        # Анализ по числовым колонкам
        numeric_cols = [c for c in columns if any(isinstance(r.get(c), (int, float)) for r in rows[:10])]
        
        for col_name in numeric_cols[:3]:  # Максимум 3 числовые колонки
            cell = _set_cell(sheet_analytics, row=current_row, column=1, value=f'Статистика: {col_name}')
            cell.font = Font(name='Arial', size=12, bold=True, color='2ECC71')
            current_row += 1
            
            # Заголовки статистики
            stats_headers = ['Показатель', 'Минимум', 'Среднее', 'Максимум']
            for idx, h in enumerate(stats_headers, 1):
                cell = _set_cell(sheet_analytics, row=current_row, column=idx, value=h)
                cell.font = header_font
                cell.fill = header_fill
                cell.alignment = header_align
                cell.border = thin_border
            current_row += 1
            
            # Вычисляем статистику
            values = [float(r.get(col_name)) for r in rows if r.get(col_name) and hasattr(r.get(col_name), '__float__')]
            if values:
                stats = [
                    ('Минимум', min(values)),
                    ('Среднее', sum(values) / len(values)),
                    ('Максимум', max(values))
                ]
                for stat_name, stat_val in stats:
                    _set_cell(sheet_analytics, row=current_row, column=1, value=stat_name).border = thin_border
                    cell = _set_cell(sheet_analytics, row=current_row, column=2, value=stat_val)
                    cell.border = thin_border
                    cell.number_format = '#,##0.##'
                    cell.alignment = center_align
                    current_row += 1
            
            current_row += 2
        
        # Анализ по текстовым колонкам (группировка)
        text_cols = [c for c in columns if not any(isinstance(r.get(c), (int, float)) for r in rows[:10])]
        
        for col_name in text_cols[:2]:  # Максимум 2 текстовые колонки
            cell = _set_cell(sheet_analytics, row=current_row, column=1, value=f'Группировка по: {col_name}')
            cell.font = Font(name='Arial', size=12, bold=True, color='2ECC71')
            current_row += 1
            
            # Заголовки
            group_headers = [col_name, 'Количество', 'Процент']
            for idx, h in enumerate(group_headers, 1):
                cell = _set_cell(sheet_analytics, row=current_row, column=idx, value=h)
                cell.font = header_font
                cell.fill = header_fill
                cell.alignment = header_align
                cell.border = thin_border
            current_row += 1
            
            # Группируем
            groups = defaultdict(int)
            for row in rows:
                val = row.get(col_name)
                if val:
                    groups[str(val)] += 1
            
            total = sum(groups.values())
            for group_name, count in sorted(groups.items(), key=lambda x: -x[1])[:10]:  # Топ-10
                _set_cell(sheet_analytics, row=current_row, column=1, value=group_name).border = thin_border
                cell = _set_cell(sheet_analytics, row=current_row, column=2, value=count)
                cell.border = thin_border
                cell.alignment = center_align
                percent = (count / total * 100) if total > 0 else 0
                cell = _set_cell(sheet_analytics, row=current_row, column=3, value=percent)
                cell.border = thin_border
                cell.number_format = '0.0"%"'
                cell.alignment = center_align
                current_row += 1
            
            current_row += 2
        
        # Ширина колонок
        sheet_analytics.column_dimensions['A'].width = 30
        sheet_analytics.column_dimensions['B'].width = 15
        sheet_analytics.column_dimensions['C'].width = 15
        sheet_analytics.column_dimensions['D'].width = 15
        
        # ═══════════════════════════════════════════════════════
        #  ЛИСТ 3: СТАТИСТИКА
        # ═══════════════════════════════════════════════════════
        sheet_stats = workbook.create_sheet('Статистика')
        
        cell = _set_cell(sheet_stats, row=1, column=1, value='ОБЩАЯ СТАТИСТИКА')
        cell.font = title_font
        sheet_stats.merge_cells('A1:B1')
        
        current_row = 3
        stats_data = [
            ('Всего записей', len(rows)),
            ('Дата формирования', datetime.now().strftime('%d.%m.%Y %H:%M')),
        ]
        
        for label, value in stats_data:
            _set_cell(sheet_stats, row=current_row, column=1, value=label).font = Font(bold=True)
            _set_cell(sheet_stats, row=current_row, column=2, value=value)
            current_row += 1
        
        sheet_stats.column_dimensions['A'].width = 30
        sheet_stats.column_dimensions['B'].width = 25
        
        # ═══════════════════════════════════════════════════════
        #  ЛИСТ 4: ГРАФИКИ
        # ═══════════════════════════════════════════════════════
        try:
            import matplotlib
            matplotlib.use('Agg')
            import matplotlib.pyplot as plt
            from openpyxl.drawing.image import Image as ExcelImage
            import tempfile
            import os
            
            sheet_charts = workbook.create_sheet('Графики')
            
            # Настройка стилей matplotlib
            plt.rcParams['font.family'] = 'DejaVu Sans'
            plt.rcParams['axes.facecolor'] = '#F8F9FA'
            plt.rcParams['figure.facecolor'] = '#FFFFFF'
            plt.rcParams['text.color'] = '#2C2A26'
            plt.rcParams['axes.labelcolor'] = '#2C2A26'
            plt.rcParams['xtick.color'] = '#2C2A26'
            plt.rcParams['ytick.color'] = '#2C2A26'
            
            chart_colors = ['#2ecc71', '#3498db', '#9b59b6', '#e67e22', '#1abc9c', '#e74c3c', '#f1c40f']
            
            # Заголовок
            cell = _set_cell(sheet_charts, row=1, column=1, value='ГРАФИКИ И ДИАГРАММЫ')
            cell.font = title_font
            sheet_charts.merge_cells('A1:F1')
            
            current_row = 3
            temp_files = []  # Список временных файлов для удаления после сохранения
            
            # График 1: Распределение по типу маршрута
            type_col = None
            for c in columns:
                if 'type' in c.lower() or 'тип' in c.lower():
                    type_col = c
                    break
            
            if type_col:
                type_counts = defaultdict(int)
                for row in rows:
                    val = row.get(type_col)
                    if val:
                        type_counts[str(val)] += 1
                
                if type_counts:
                    cell = _set_cell(sheet_charts, row=current_row, column=1, value=f'Распределение по: {type_col}')
                    cell.font = Font(name='Arial', size=12, bold=True, color='2ECC71')
                    current_row += 1
                    
                    # Круговая диаграмма
                    fig, ax = plt.subplots(figsize=(10, 6))
                    labels = list(type_counts.keys())
                    sizes = list(type_counts.values())
                    colors = chart_colors[:len(labels)]
                    
                    wedges, texts, autotexts = ax.pie(
                        sizes, labels=labels, autopct='%1.1f%%',
                        colors=colors, startangle=90
                    )
                    ax.set_title(tr('Распределение по типу'), fontsize=14, fontweight='bold', pad=20)
                    
                    # Сохраняем в временный файл
                    with tempfile.NamedTemporaryFile(suffix='.png', delete=False) as tmp:
                        tmp_path = tmp.name
                    temp_files.append(tmp_path)
                    
                    fig.savefig(tmp_path, dpi=150, bbox_inches='tight', facecolor='white')
                    plt.close(fig)
                    
                    # Вставляем в Excel
                    img = ExcelImage(tmp_path)
                    img.width = 600
                    img.height = 400
                    sheet_charts.add_image(img, f'A{current_row}')
                    current_row += 25
            
            # График 2: Гистограмма по числовой колонке
            numeric_cols = [c for c in columns if any(isinstance(r.get(c), (int, float)) for r in rows[:10])]
            
            if numeric_cols:
                num_col = numeric_cols[0]  # Берём первую числовую колонку
                values = [float(r.get(num_col)) for r in rows if r.get(num_col) and hasattr(r.get(num_col), '__float__')]
                
                if values:
                    cell = _set_cell(sheet_charts, row=current_row, column=1, value=f'Гистограмма: {num_col}')
                    cell.font = Font(name='Arial', size=12, bold=True, color='2ECC71')
                    current_row += 1
                    
                    fig, ax = plt.subplots(figsize=(10, 6))
                    ax.hist(values, bins=10, color='#2ecc71', edgecolor='black', alpha=0.7)
                    ax.set_title(tr_fmt('Распределение: {column}', column=num_col), fontsize=14, fontweight='bold', pad=20)
                    ax.set_xlabel(num_col, fontsize=12)
                    ax.set_ylabel('Количество', fontsize=12)
                    ax.grid(axis='y', alpha=0.3)
                    
                    with tempfile.NamedTemporaryFile(suffix='.png', delete=False) as tmp:
                        tmp_path = tmp.name
                    temp_files.append(tmp_path)
                    
                    fig.savefig(tmp_path, dpi=150, bbox_inches='tight', facecolor='white')
                    plt.close(fig)
                    
                    img = ExcelImage(tmp_path)
                    img.width = 600
                    img.height = 400
                    sheet_charts.add_image(img, f'A{current_row}')
                    current_row += 25
            
            # Ширина колонок
            sheet_charts.column_dimensions['A'].width = 20
            sheet_charts.column_dimensions['B'].width = 15
            sheet_charts.column_dimensions['C'].width = 15
            
        except Exception as e:
            # Если графики не удалось создать, добавляем лист с ошибкой
            sheet_charts = workbook.create_sheet('Графики')
            cell = _set_cell(sheet_charts, row=1, column=1, value='Графики не удалось создать')
            cell.font = Font(color='FF0000')
            cell = _set_cell(sheet_charts, row=2, column=1, value=str(e))

    buffer = io.BytesIO()
    workbook.save(buffer)
    result = buffer.getvalue()
    
    # Удаляем временные файлы ПОСЛЕ сохранения
    if 'temp_files' in locals():
        for tmp_path in temp_files:
            try:
                os.unlink(tmp_path)
            except OSError:
                pass
    
    return result


def _pdf_bytes(columns: list[str], rows: list[dict]) -> bytes:
    """Экспорт в PDF в стиле приложения (зелёный акцент, читаемые цвета)."""
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.units import mm
    from reportlab.lib.colors import HexColor
    from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    import io, os

    # Регистрация кириллического шрифта
    font_name = 'Helvetica'
    font_paths = [
        'C:/Windows/Fonts/arial.ttf', 'C:/Windows/Fonts/ARIAL.TTF',
        '/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf',
    ]
    for fp in font_paths:
        if os.path.exists(fp):
            try:
                pdfmetrics.registerFont(TTFont('Cyr', fp))
                pdfmetrics.registerFont(TTFont('Cyr-Bold', fp))
                font_name = 'Cyr'
                break
            except Exception:
                pass

    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=15*mm, rightMargin=15*mm,
                            topMargin=15*mm, bottomMargin=15*mm)

    ACCENT = HexColor('#2ecc71')
    TEXT_DARK = HexColor('#1e1e2e')
    ROW1 = HexColor('#f0f4f0')
    ROW2 = HexColor('#ffffff')
    BORDER = HexColor('#dddddd')
    HEAD_TEXT = HexColor('#ffffff')

    header_style = ParagraphStyle('H', fontName=f'{font_name}-Bold', fontSize=8,
                                   textColor=HEAD_TEXT, alignment=1)
    cell_style = ParagraphStyle('C', fontName=font_name, fontSize=8, textColor=TEXT_DARK)
    cell_center = ParagraphStyle('CC', parent=cell_style, alignment=1)

    story = []
    story.append(Spacer(1, 5 * mm))

    # Заголовок таблицы
    hdr = [Paragraph(str(c), header_style) for c in columns]
    table_data = [hdr]

    # Строки данных
    for row in rows:
        table_data.append([
            Paragraph(str(_csv_value(row.get(col))), cell_center) for col in columns
        ])

    col_count = len(columns)
    col_widths = [(170 * mm) // col_count] * col_count
    t = Table(table_data, colWidths=col_widths, repeatRows=1)

    style_cmds = [
        ('FONTNAME', (0, 0), (-1, 0), f'{font_name}-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 8),
        ('TEXTCOLOR', (0, 0), (-1, 0), HEAD_TEXT),
        ('BACKGROUND', (0, 0), (-1, 0), ACCENT),
        ('TEXTCOLOR', (0, 1), (-1, -1), TEXT_DARK),
        ('ALIGN', (0, 0), (-1, 0), 'CENTER'),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('BOX', (0, 0), (-1, -1), 0.5, BORDER),
        ('INNERGRID', (0, 0), (-1, -1), 0.3, BORDER),
        ('TOPPADDING', (0, 0), (-1, -1), 4),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
    ]
    for i in range(1, len(table_data)):
        bg = ROW1 if i % 2 == 1 else ROW2
        style_cmds.append(('BACKGROUND', (0, i), (-1, i), bg))
    t.setStyle(TableStyle(style_cmds))
    story.append(t)

    doc.build(story)
    result = buf.getvalue()
    buf.close()
    if not result.startswith(b"%PDF-"):
        raise ServiceError("PDF не был сформирован")
    return result


def paginate_records(records: list[dict], page: int, page_size: int) -> tuple[list[dict], int]:
    if page_size < 1:
        raise ValueError("Размер страницы должен быть положительным")
    page_count = max(1, math.ceil(len(records) / page_size))
    current_page = min(max(page, 0), page_count - 1)
    start = current_page * page_size
    return records[start:start + page_size], page_count


def generate_full_report(session: Optional[Session], report_type: str, output_path: str) -> list[str]:
    """Генерирует полноценный отчёт с графиками и аналитикой через reports.py."""
    session = require_user(session)
    # reports.py входит в сборку PyInstaller как модуль: отдельного файла рядом с программой
    # может не быть, поэтому проверяем наличие модуля, а не файла.
    try:
        import reports
    except ImportError as exc:
        raise ServiceError(tr_fmt("Модуль отчётов недоступен: {error}", error=exc))
    try:
        if report_type == 'statistical':
            report = reports.StatisticalReport()
        elif report_type == 'detailed_routes':
            report = reports.DetailedReport(report_type='routes')
        elif report_type == 'detailed_tours':
            report = reports.DetailedReport(report_type='tours')
        else:
            raise ServiceError(tr_fmt("Неизвестный тип отчёта: {type}", type=report_type))
        if report.generate_report(output_path) is False:
            raise ServiceError(tr("Не удалось собрать данные для отчёта"))

        AuditRepo.log("Генерация отчёта", "Успех", session.user_id, output_path, f"Тип: {report_type}")
        return [output_path]
    except Exception as e:
        raise ServiceError(tr_fmt("Ошибка генерации отчёта: {error}", error=e))


def export_data(
    session: Optional[Session], dataset: str, columns: list[str], fmt: str, path: str,
    filters: Optional[dict] = None, csv_delimiter: str = ";",
    csv_encoding: str = "utf-8-sig", selected_ids: Optional[list[int]] = None,
) -> list[str]:
    """Экспортирует выбранный набор данных (маршруты, точки или заповедники) в выбранный файл с учётом фильтров."""
    session = require_user(session)
    if fmt not in EXPORT_FORMATS:
        raise ServiceError("Неизвестный формат файла")
    if dataset not in DATASETS:
        raise ServiceError("Неизвестный набор данных")
    if selected_ids is not None:
        if dataset != "routes":
            raise ServiceError("Экспорт выбранных строк доступен только для маршрутов")
        if not selected_ids or any(
            isinstance(route_id, bool) or not isinstance(route_id, int) or route_id < 1
            for route_id in selected_ids
        ):
            raise ServiceError("Выберите хотя бы один маршрут для экспорта")
    chosen = [c for c, _ in DATASETS[dataset]["columns"] if c in columns]
    if not chosen:
        raise ServiceError("Выберите хотя бы одну колонку")
    export_filters = dict(filters or {})
    if dataset == "routes" and not session.is_admin:
        export_filters["show_deleted"] = False
    rows = load_dataset(dataset, export_filters, selected_ids)
    if fmt == "CSV":
        content = _csv_bytes(chosen, rows, csv_delimiter, csv_encoding)
    elif fmt == "Excel":
        content = _excel_bytes({DATASETS[dataset]["title"]: (chosen, rows)})
    elif fmt == "PDF":
        content = _pdf_bytes(chosen, rows)
    else:
        content = json.dumps([{c: r.get(c) for c in chosen} for r in rows], ensure_ascii=False, indent=2).encode("utf-8")
    write_file(path, content)
    AuditRepo.log("Экспорт данных", "Успех", session.user_id, path,
                  f"{DATASETS[dataset]['title']}; формат {fmt}"
                  + (f"; выбранных строк {len(rows)}" if selected_ids is not None else ""))
    return [path]


@dataclass
class ImportResult:
    dataset: str
    added: int = 0
    updated: int = 0
    skipped: int = 0
    errors: list[tuple[int, str, str]] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.errors

    def summary(self) -> str:
        return tr("Добавлено {added} · обновлено {updated} · пропущено {skipped}").format(
            added=self.added, updated=self.updated, skipped=self.skipped
        )


IMPORT_REQUIRED = {
    "routes": ["name", "route_type", "distance_km", "duration_h", "region"],
    "points": ["name", "latitude", "longitude", "reserve"],
    "reserves": ["name", "region"],
}
IMPORT_FIELDS = {
    "routes": ["name", "route_type", "distance_km", "duration_h", "region", "description"],
    "points": ["name", "latitude", "longitude", "altitude_m", "reserve", "route", "description"],
    "reserves": ["name", "region", "description"],
}
IMPORT_FIELD_LABELS = {
    "name": "Название",
    "route_type": "Тип маршрута",
    "distance_km": "Протяжённость, км",
    "duration_h": "Время, ч",
    "region": "Регион",
    "description": "Описание",
    "latitude": "Широта",
    "longitude": "Долгота",
    "altitude_m": "Высота, м",
    "reserve": "Заповедник",
    "route": "Маршрут",
}
MAX_REPORTED_ERRORS = 1000
MAX_AUDIT_IMPORT_ERRORS = 100


def _import_error_details(errors: list[tuple[int, str, str]], total: int) -> str:
    examples = [
        f"строка {line}, поле {column}: {reason[:100]}"
        for line, column, reason in errors[:MAX_AUDIT_IMPORT_ERRORS]
    ]
    omitted = max(0, total - len(examples))
    details = f"Ошибок {total}"
    if examples:
        details += "; " + "; ".join(examples)
    if omitted:
        details += f"; ещё не перечислено: {omitted}"
    return details


def _normalize_cell(value: Any) -> Any:
    if isinstance(value, str):
        value = value.strip()
        return value or None
    return value


def _read_csv(path: str) -> list[dict]:
    with open(path, encoding="utf-8-sig", newline="") as handle:
        first = handle.readline()
        delimiter = ";" if ";" in first or "," not in first else ","
        handle.seek(0)
        return [dict(r) for r in csv.DictReader(handle, delimiter=delimiter)]


def _read_excel(path: str) -> list[dict]:
    from openpyxl import load_workbook

    workbook = load_workbook(path, read_only=True, data_only=True)
    try:
        sheet = workbook.worksheets[0]
        rows = sheet.iter_rows(values_only=True)
        header = next(rows, None)
        if not header:
            return []
        names = [str(h).strip() if h is not None else "" for h in header]
        return [dict(zip(names, row)) for row in rows if any(c is not None for c in row)]
    finally:
        workbook.close()


def _read_json(path: str, dataset: str) -> list[dict]:
    with open(path, encoding="utf-8-sig") as handle:
        data = json.load(handle)
    if isinstance(data, dict):
        data = data.get(dataset)
    if not isinstance(data, list) or not all(isinstance(r, dict) for r in data):
        raise ServiceError("JSON должен содержать список объектов")
    return data


def read_import_file(path: str, dataset: str) -> list[dict]:
    suffix = Path(path).suffix.lower()
    try:
        if suffix == ".csv":
            raw = _read_csv(path)
        elif suffix in (".xlsx", ".xlsm"):
            raw = _read_excel(path)
        elif suffix == ".json":
            raw = _read_json(path, dataset)
        else:
            raise ServiceError("Поддерживаются файлы CSV, Excel (.xlsx) и JSON")
    except (OSError, UnicodeDecodeError) as exc:
        raise FileAccessError("Не удалось прочитать файл: нет доступа или неверная кодировка") from exc
    except (json.JSONDecodeError, csv.Error) as exc:
        raise ServiceError("Файл повреждён или имеет неверный формат") from exc
    except ServiceError:
        raise
    except Exception as exc:
        raise ServiceError("Не удалось разобрать файл: проверьте формат") from exc
    return [
        {str(k).strip().lower(): _normalize_cell(v) for k, v in row.items() if k is not None}
        for row in raw
    ]


def preview_import_file(path: str, dataset: str, limit: int = 10) -> dict:
    if dataset not in IMPORT_FIELDS:
        raise ServiceError("Неизвестный набор данных")
    if limit < 1:
        raise ValueError("Размер предпросмотра должен быть положительным")
    rows = read_import_file(path, dataset)
    if not rows:
        raise ServiceError("Файл не содержит данных")
    headers = list(dict.fromkeys(key for row in rows for key in row))
    return {"headers": headers, "rows": rows[:limit], "total": len(rows)}


def map_import_columns(rows: list[dict], mapping: dict[str, str]) -> list[dict]:
    sources = set().union(*(row.keys() for row in rows)) if rows else set()
    targets = list(mapping.values())
    if any(source not in sources for source in mapping):
        raise ServiceError("Сопоставление содержит колонку, которой нет в файле")
    if len(targets) != len(set(targets)):
        raise ServiceError("Одну колонку нельзя сопоставить нескольким полям")
    return [
        {mapping[source]: value for source, value in row.items() if source in mapping}
        for row in rows
    ]


def _to_float(value: Any) -> Optional[float]:
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return float(value)
    try:
        return float(str(value).replace(" ", "").replace(",", "."))
    except (TypeError, ValueError):
        return None


class _RowChecker:
    def __init__(self, errors: list[tuple[int, str, str]]):
        self.errors = errors
        self.line = 0

    def error(self, field_name: str, reason: str) -> None:
        self.errors.append((self.line, field_name, reason))

    def text(self, row: dict, name: str, required: bool, max_len: int) -> Optional[str]:
        value = row.get(name)
        if value is None:
            if required:
                self.error(name, "не может быть пустым")
            return None
        value = str(value)
        if len(value) > max_len:
            self.error(name, f"длина больше {max_len} символов")
            return None
        return value

    def number(self, row: dict, name: str, required: bool, low: float, high: float,
               exclusive_low: bool = False) -> Optional[float]:
        value = row.get(name)
        if value is None:
            if required:
                self.error(name, "не может быть пустым")
            return None
        number = _to_float(value)
        if number is None or math.isnan(number):
            self.error(name, "ожидается число")
            return None
        if number < low or number > high or (exclusive_low and number == low):
            bound = f"больше {low:g}" if exclusive_low else f"не меньше {low:g}"
            self.error(name, f"значение должно быть {bound} и не больше {high:g}")
            return None
        return number


def _canonical_region(checker: "_RowChecker", row: dict, required: bool) -> Optional[str]:
    value = checker.text(row, "region", required, 100)
    if value is None:
        return None
    for region in REGIONS:
        if region.casefold() == value.casefold():
            return region
    checker.error("region", f"допустимый регион: {', '.join(REGIONS)}")
    return None


def _check_routes(rows: list[dict], errors: list) -> tuple[list[dict], int]:
    checker = _RowChecker(errors)
    types = {t.casefold(): t for t in ROUTE_TYPES}
    records, seen, duplicates = [], set(), 0
    for index, row in enumerate(rows, 2):
        checker.line = index
        before = len(errors)
        name = checker.text(row, "name", True, 150)
        region = _canonical_region(checker, row, True)
        description = checker.text(row, "description", False, 65000)
        raw_type = row.get("route_type")
        route_type = types.get(str(raw_type).casefold()) if raw_type is not None else None
        if raw_type is None:
            checker.error("route_type", "не может быть пустым")
        elif route_type is None:
            checker.error("route_type", f"неизвестный тип «{raw_type}» (Пеший, Водный, Горный)")
        distance = checker.number(row, "distance_km", True, 0, 999999.99, exclusive_low=True)
        duration = checker.number(row, "duration_h", True, 0, 9999.99, exclusive_low=True)
        if len(errors) > before:
            continue
        key = (name.casefold(), region.casefold())
        if key in seen:
            duplicates += 1
            continue
        seen.add(key)
        records.append({
            "name": name, "region": region, "description": description,
            "route_type": route_type, "distance_km": distance, "duration_h": duration,
            "line": index,
        })
    return records, duplicates


def _check_points(rows: list[dict], errors: list) -> tuple[list[dict], int]:
    checker = _RowChecker(errors)
    reserves = {r["name"].casefold(): r["id"] for r in ReserveRepo.list_all()}
    route_names = {r["name"].casefold() for r in RouteRepo.list_brief()}
    records, seen, duplicates = [], set(), 0
    for index, row in enumerate(rows, 2):
        checker.line = index
        before = len(errors)
        name = checker.text(row, "name", True, 150)
        description = checker.text(row, "description", False, 65000)
        lat = checker.number(row, "latitude", True, -90, 90)
        lon = checker.number(row, "longitude", True, -180, 180)
        altitude = checker.number(row, "altitude_m", False, 0, 99999)
        reserve = checker.text(row, "reserve", True, 150)
        reserve_id = None
        if reserve is not None:
            reserve_id = reserves.get(reserve.casefold())
            if reserve_id is None:
                checker.error("reserve", f"заповедник «{reserve}» не найден в справочнике")
        route = checker.text(row, "route", False, 150)
        if route is not None and route.casefold() not in route_names:
            checker.error("route", f"маршрут «{route}» не найден")
        if len(errors) > before:
            continue
        key = (name.casefold(), round(lat, 6), round(lon, 6), (route or "").casefold())
        if key in seen:
            duplicates += 1
            continue
        seen.add(key)
        records.append({
            "name": name, "description": description, "latitude": lat, "longitude": lon,
            "altitude_m": altitude or 0.0, "reserve_id": reserve_id, "route": route,
            "line": index,
        })
    return records, duplicates


def _check_reserves(rows: list[dict], errors: list) -> tuple[list[dict], int]:
    checker = _RowChecker(errors)
    records, seen, duplicates = [], set(), 0
    for index, row in enumerate(rows, 2):
        checker.line = index
        before = len(errors)
        name = checker.text(row, "name", True, 150)
        region = _canonical_region(checker, row, True)
        description = checker.text(row, "description", False, 65000)
        if len(errors) > before:
            continue
        if name.casefold() in seen:
            duplicates += 1
            continue
        seen.add(name.casefold())
        records.append({"name": name, "region": region, "description": description, "line": index})
    return records, duplicates


IMPORT_CHUNK_SIZE = 5000  # размер пакета для пакетной обработки больших файлов (до 100 000+ записей)


def _iter_chunks(seq: list, chunk_size: int):
    """Ленивый итератор по чанкам фиксированного размера."""
    for i in range(0, len(seq), chunk_size):
        yield seq[i:i + chunk_size]


def import_data(
    session: Optional[Session], path: str, dataset: str, mapping: Optional[dict[str, str]] = None,
    progress_callback=None,
) -> ImportResult:
    """Импортирует файл транзакционно с пакетной обработкой до 100 000+ записей.

    Обработка идёт чанками по IMPORT_CHUNK_SIZE записей. При любой ошибке
    все изменения откатываются (единая транзакция).
    """
    session = require_user(session)
    if dataset not in IMPORT_REQUIRED:
        raise ServiceError("Неизвестный набор данных")
    file_name = Path(path).name
    try:
        rows = read_import_file(path, dataset)
        if mapping is not None:
            if any(target not in IMPORT_FIELDS[dataset] for target in mapping.values()):
                raise ServiceError("Сопоставление содержит неизвестное поле")
            rows = map_import_columns(rows, mapping)
    except ServiceError as exc:
        AuditRepo.log("Импорт данных", "Ошибка", session.user_id, file_name, str(exc))
        raise
    if not rows:
        AuditRepo.log("Импорт данных", "Ошибка", session.user_id, file_name, "Файл пуст")
        raise ServiceError("Файл не содержит данных")

    columns = set().union(*(row.keys() for row in rows))
    result = ImportResult(dataset)

    missing = [c for c in IMPORT_REQUIRED[dataset] if c not in columns]
    if missing:
        result.errors = [(1, c, "обязательная колонка не найдена в файле") for c in missing]
        AuditRepo.log(
            "Импорт данных", "Ошибка", session.user_id, file_name,
            f"{DATASETS[dataset]['title']}: нет колонок {', '.join(missing)}",
        )
        return result

    checker = {"routes": _check_routes, "points": _check_points, "reserves": _check_reserves}[dataset]
    records, duplicates = checker(rows, result.errors)
    if result.errors:
        total = len(result.errors)
        details = _import_error_details(result.errors, total)
        del result.errors[MAX_REPORTED_ERRORS:]
        AuditRepo.log(
            "Импорт данных", "Ошибка", session.user_id, file_name,
            f"{DATASETS[dataset]['title']}: {details}; данные не изменены",
        )
        return result

    # Пакетная обработка: разбиваем на чанки по IMPORT_CHUNK_SIZE.
    # Вся операция в одной транзакции — откат при ошибке в любом чанке.
    total_added = total_updated = total_skipped = 0
    total_chunks = max(1, math.ceil(len(records) / IMPORT_CHUNK_SIZE))
    try:
        with mysql_transaction():
            for chunk_idx, chunk in enumerate(_iter_chunks(records, IMPORT_CHUNK_SIZE), start=1):
                if dataset == "routes":
                    added, updated, skipped = ImportRepo.routes(
                        chunk, session.user_id, session.is_admin
                    )
                elif dataset == "points":
                    added, updated, skipped = ImportRepo.points(chunk, session.is_admin)
                else:
                    added, updated, skipped = ImportRepo.reserves(chunk, session.is_admin)
                total_added += added
                total_updated += updated
                total_skipped += skipped
                if progress_callback is not None:
                    progress_callback(chunk_idx, total_chunks, len(chunk))
    except ImportPermissionError as exc:
        result.errors = [(exc.line, "name", str(exc))]
        AuditRepo.log(
            "Импорт данных", "Ошибка", session.user_id, file_name,
            f"{exc}; строка {exc.line}, данные не изменены",
        )
        return result
    except DatabaseError as exc:
        result.errors = [(0, "—", f"{exc}. Все изменения отменены")]
        AuditRepo.log(
            "Импорт данных", "Ошибка", session.user_id, file_name, f"Откат транзакции: {exc}"
        )
        return result

    result.added = total_added
    result.updated = total_updated
    result.skipped = total_skipped + duplicates
    AuditRepo.log(
        "Импорт данных", "Успех", session.user_id, file_name,
        f"{DATASETS[dataset]['title']}: добавлено {result.added}, обновлено {result.updated}, "
        f"пропущено {result.skipped} ({total_chunks} пакет(ов) по {IMPORT_CHUNK_SIZE})",
    )
    return result


AUDIT_EXPORT_COLUMNS = ["Дата/время", "Пользователь", "Действие", "Объект", "Результат", "Детали"]


def export_audit(session: Optional[Session], rows: list[dict], path: str) -> None:
    session = require_admin(session)
    buffer = io.StringIO(newline="")
    writer = csv.writer(buffer, delimiter=";", lineterminator="\r\n")
    writer.writerow(AUDIT_EXPORT_COLUMNS)
    for row in rows:
        writer.writerow([
            row["created_at"].strftime("%d.%m.%Y %H:%M:%S"), row["user_login"] or "",
            row["action"], row["object"] or "", row["result"], row["details"] or "",
        ])
    write_file(path, buffer.getvalue().encode("utf-8-sig"))
    AuditRepo.log("Экспорт журнала аудита", "Успех", session.user_id, path, f"Записей: {len(rows)}")


def log_settings_change(session: Optional[Session], what: str) -> None:
    session = require_admin(session)
    AuditRepo.log("Изменение настроек", "Успех", session.user_id, what)
