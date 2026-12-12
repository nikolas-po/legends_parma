"""Резервное копирование «Легенды Пармы»: одинаково на Windows, Linux и macOS.

Что делает модуль:
  - хранит настройки бэкапов в локальной базе приложения (app_settings), пароль шифрования — в зашифрованном виде;
  - создаёт дамп MySQL средствами Python (dbdump.py): внешние программы mysqldump и mysql не нужны;
  - упаковывает дамп в zip; еженедельные и ежемесячные копии добавляют файлы проекта (если включено);
  - шифрует архив паролем: AES-256-GCM, ключ выводится через Argon2id (argon2-cffi), соль случайная;
    архивы прежнего формата (PBKDF2) читаются;
  - удаляет старые копии только своего формата и только в папке своего типа (daily / weekly / monthly);
  - копирует архив в дополнительную папку (облачный диск, сетевой ресурс), если она задана;
  - проверяет восстановление через backup_verify, если заданы LP_BACKUP_VERIFY_USER и LP_BACKUP_VERIFY_PASSWORD;
  - не даёт запускать два бэкапа одновременно (файл-замок, работает на всех ОС);
  - восстанавливает архив: без флага подтверждения только показывает план.
Расписание выполняет сама программа (backup_scheduler.py): фоновым потоком или командой --scheduler.

Структура архивов: <папка бэкапов>/<тип>/<тип>_<ГГГГММДД_ЧЧММСС>.zip (или .zip.enc при шифровании).
"""
from __future__ import annotations

import datetime as dt
import fnmatch
import hashlib
import json
import logging
import os
import re
import secrets
import shutil
import struct
import sys
import tempfile
import time
import zipfile
from contextlib import contextmanager
from dataclasses import asdict, dataclass, field, fields
from pathlib import Path
from typing import Iterator, Optional

import config
import dbdump
from connection import delete_setting, get_setting, open_admin_connection, set_setting
from security import protect_secret, unprotect_secret

log = logging.getLogger("legends_parma")

KINDS = ("daily", "weekly", "monthly")
KIND_LABELS = {"daily": "Ежедневный", "weekly": "Еженедельный", "monthly": "Ежемесячный"}
WEEKDAY_NAMES = ("Понедельник", "Вторник", "Среда", "Четверг", "Пятница", "Суббота", "Воскресенье")

SETTINGS_KEY = "backup_settings"
PASSWORD_KEY = "backup_password"
LAST_RUNS_KEY = "backup_last_runs"

MAGIC_V1 = b"LPBK1"          # прежний формат: PBKDF2-SHA256, 600 000 итераций
MAGIC_V2 = b"LPBK2"          # текущий формат: Argon2id; параметры хранятся в заголовке
PBKDF2_ITERATIONS = 600_000
ARGON2_TIME_COST = 3
ARGON2_MEMORY_KIB = 65536    # 64 МиБ
ARGON2_PARALLELISM = 2
_V2_HEADER = struct.Struct(">BIB")   # время, память (КиБ), параллельность
_V2_HEADER_LEN = len(MAGIC_V2) + _V2_HEADER.size + 16 + 12   # magic + параметры + соль + nonce

LOCK_NAME = "backup.lock"
LOCK_STALE_SECONDS = 2 * 3600

EXCLUDE_DIRS = {"venv", ".venv", "build", "release", "dist", "__pycache__", ".pytest_cache",
                ".mypy_cache", "data", ".git", "node_modules"}
EXCLUDE_PATTERNS = ("*.pyc", "*.log", ".env", "*.exe", "*.dll", "*.spec", "*.zip", "*.zip.enc")

ARCHIVE_RE = re.compile(r"^(daily|weekly|monthly)_(\d{8}_\d{6})\.zip(\.enc)?$")


class BackupError(Exception):
    """Ошибка бэкапа с текстом для пользователя."""


class BackupBusyError(BackupError):
    """Бэкап уже выполняется (в этой программе или в другом процессе)."""


@dataclass
class BackupSettings:
    root: str = ""                 # папка бэкапов; пусто = <данные приложения>/backups
    copy_dir: str = ""             # дополнительная папка (облако, сетевой диск); пусто = нет
    project_dir: str = ""          # папка файлов проекта; пусто = папка приложения (только при запуске из исходников)
    include_files: bool = False    # еженедельные и ежемесячные копии включают файлы проекта
    keep_daily: int = 12
    keep_weekly: int = 6
    keep_monthly: int = 7
    daily_time: str = "22:00"      # время запуска расписания, ЧЧ:ММ
    weekly_day: int = 1            # 0 — понедельник … 6 — воскресенье
    monthly_day: int = 8           # 1…28
    encrypt: bool = False          # шифровать архивы паролем (пароль хранится отдельно, зашифрованным)
    verify_after: bool = True      # проверять восстановление после бэкапа (нужны LP_BACKUP_VERIFY_*)
    schedule_enabled: bool = False # выполнять расписание программой (фоново или командой --scheduler)
    telegram_chat_id: str = ""    # Chat ID для уведомлений о бэкапах в Telegram; пусто = без уведомлений (токен бота — в настройках программы)


# ---------- настройки ----------

def default_root() -> Path:
    return config.user_data_dir() / "backups"


def _default_project_dir() -> str:
    return "" if getattr(sys, "frozen", False) else str(config.BASE_DIR)


def _parse_time(value: str) -> Optional[tuple[int, int]]:
    match = re.fullmatch(r"\s*(\d{1,2}):(\d{2})\s*", value or "")
    if not match:
        return None
    hour, minute = int(match.group(1)), int(match.group(2))
    if hour > 23 or minute > 59:
        return None
    return hour, minute


def validate_settings(s: BackupSettings) -> dict[str, str]:
    errors: dict[str, str] = {}
    if _parse_time(s.daily_time) is None:
        errors["daily_time"] = "Время в формате ЧЧ:ММ (например, 22:00)"
    for name, limit in (("keep_daily", 365), ("keep_weekly", 104), ("keep_monthly", 120)):
        value = getattr(s, name)
        if not isinstance(value, int) or not 1 <= value <= limit:
            errors[name] = f"Число копий от 1 до {limit}"
    if not isinstance(s.weekly_day, int) or not 0 <= s.weekly_day <= 6:
        errors["weekly_day"] = "Выберите день недели"
    if not isinstance(s.monthly_day, int) or not 1 <= s.monthly_day <= 28:
        errors["monthly_day"] = "День месяца от 1 до 28"
    if s.root and not Path(s.root).expanduser().is_absolute():
        errors["root"] = "Укажите полный путь к папке"
    if s.copy_dir and not Path(s.copy_dir).expanduser().is_absolute():
        errors["copy_dir"] = "Укажите полный путь к папке"
    from notifier import chat_id_error  # локальный импорт: notifier зависит от secrets_store
    if chat_id_error(s.telegram_chat_id):
        errors["telegram_chat_id"] = chat_id_error(s.telegram_chat_id)
    return errors


def load_settings() -> BackupSettings:
    """Настройки из локальной базы; отсутствующие и некорректные поля заменяются значениями по умолчанию."""
    base = BackupSettings(project_dir=_default_project_dir(),
                          include_files=not getattr(sys, "frozen", False))
    raw = get_setting(SETTINGS_KEY, "")
    if not raw:
        return base
    try:
        data = json.loads(raw)
    except ValueError:
        log.warning("Настройки бэкапа повреждены, применены значения по умолчанию")
        return base
    known = {f.name for f in fields(BackupSettings)}
    for key, value in data.items():
        if key in known and type(value) is type(getattr(base, key)):
            setattr(base, key, value)
    return base


def save_settings(s: BackupSettings) -> None:
    errors = validate_settings(s)
    if errors:
        raise BackupError("; ".join(errors.values()))
    set_setting(SETTINGS_KEY, json.dumps(asdict(s), ensure_ascii=False))


def set_encryption_password(password: Optional[str]) -> None:
    """None — не менять; пустая строка — удалить пароль; иначе сохранить защищённо."""
    if password is None:
        return
    if password == "":
        delete_setting(PASSWORD_KEY)
        return
    set_setting(PASSWORD_KEY, protect_secret(password))


def has_encryption_password() -> bool:
    return bool(get_setting(PASSWORD_KEY, ""))


def encryption_password() -> str:
    stored = get_setting(PASSWORD_KEY, "")
    return unprotect_secret(stored) if stored else ""


def resolved_root(s: BackupSettings) -> Path:
    return Path(s.root).expanduser() if s.root else default_root()


# ---------- подключение для бэкапа ----------

def backup_target() -> dict:
    """Параметры подключения для дампа и восстановления. LP_BACKUP_DB_USER задаёт отдельную учётную запись
    (нужны права на чтение структуры, данных, триггеров, событий и процедур); иначе — рабочая учётная запись."""
    db = config.DB_CONFIG
    if os.getenv("LP_BACKUP_DB_USER"):
        user, password = os.getenv("LP_BACKUP_DB_USER", ""), os.getenv("LP_BACKUP_DB_PASSWORD", "")
    else:
        user, password = db["user"], db["password"]
    return {"host": db["host"], "port": int(db["port"]), "user": user,
            "password": password, "database": db["database"]}


def open_backup_connection(database: Optional[str] = None):
    target = backup_target()
    return open_admin_connection(target["host"], target["port"], target["user"], target["password"],
                                 database or target["database"])


# ---------- архив и шифрование ----------

def _project_files(base: Path, skip: Optional[Path]) -> list[Path]:
    files: list[Path] = []
    skip_abs = skip.resolve() if skip else None
    for root, dirs, names in os.walk(base):
        current = Path(root)
        kept = []
        for d in dirs:
            if d in EXCLUDE_DIRS:
                continue
            full = (current / d).resolve()
            if skip_abs and (full == skip_abs or skip_abs in full.parents):
                continue
            kept.append(d)
        dirs[:] = kept
        for name in names:
            if any(fnmatch.fnmatch(name, pattern) for pattern in EXCLUDE_PATTERNS):
                continue
            files.append(current / name)
    return files


def build_zip(zip_path: Path, sql_file: Path, db_name: str, files_base: Optional[Path],
              skip: Optional[Path] = None) -> None:
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        archive.write(sql_file, f"{db_name}.sql")
        if files_base is not None:
            for path in _project_files(files_base, skip):
                archive.write(path, "files/" + path.relative_to(files_base).as_posix())


def _argon2_key(password: str, salt: bytes, time_cost: int, memory_kib: int, parallelism: int) -> bytes:
    from argon2.low_level import Type, hash_secret_raw

    return hash_secret_raw(secret=password.encode("utf-8"), salt=salt, time_cost=time_cost,
                           memory_cost=memory_kib, parallelism=parallelism, hash_len=32, type=Type.ID)


def encrypt_bytes(data: bytes, password: str) -> bytes:
    """Шифрует данные AES-256-GCM. Ключ — Argon2id от пароля и случайной соли; заголовок защищён как AAD."""
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM

    salt = secrets.token_bytes(16)
    nonce = secrets.token_bytes(12)
    header = MAGIC_V2 + _V2_HEADER.pack(ARGON2_TIME_COST, ARGON2_MEMORY_KIB, ARGON2_PARALLELISM) + salt + nonce
    key = _argon2_key(password, salt, ARGON2_TIME_COST, ARGON2_MEMORY_KIB, ARGON2_PARALLELISM)
    return header + AESGCM(key).encrypt(nonce, data, header)


def decrypt_bytes(blob: bytes, password: str) -> bytes:
    from cryptography.exceptions import InvalidTag
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM

    if blob.startswith(MAGIC_V2):
        if len(blob) < _V2_HEADER_LEN + 16:
            raise BackupError("Файл не является зашифрованным архивом «Легенды Пармы»")
        time_cost, memory_kib, parallelism = _V2_HEADER.unpack_from(blob, len(MAGIC_V2))
        if not (1 <= time_cost <= 10 and 8192 <= memory_kib <= 4_194_304 and 1 <= parallelism <= 16):
            raise BackupError("Неверные параметры шифрования в архиве")
        offset = len(MAGIC_V2) + _V2_HEADER.size
        header, salt = blob[:_V2_HEADER_LEN], blob[offset:offset + 16]
        nonce, sealed = blob[offset + 16:_V2_HEADER_LEN], blob[_V2_HEADER_LEN:]
        key = _argon2_key(password, salt, time_cost, memory_kib, parallelism)
        aad = header
    elif blob.startswith(MAGIC_V1):
        if len(blob) < len(MAGIC_V1) + 28:
            raise BackupError("Файл не является зашифрованным архивом «Легенды Пармы»")
        body = blob[len(MAGIC_V1):]
        salt, nonce, sealed = body[:16], body[16:28], body[28:]
        key = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, PBKDF2_ITERATIONS, dklen=32)
        aad = MAGIC_V1
    else:
        raise BackupError("Файл не является зашифрованным архивом «Легенды Пармы»")
    try:
        return AESGCM(key).decrypt(nonce, sealed, aad)
    except InvalidTag as exc:
        raise BackupError("Неверный пароль или архив повреждён") from exc


def _move_into_place(src: Path, dst: Path) -> None:
    """Переносит файл в папку назначения. Рабочая папка и папка бэкапов могут быть на разных дисках
    (os.replace между ними не работает), поэтому файл сначала переносится во временный файл рядом
    с назначением, а затем атомарно переименовывается."""
    tmp = dst.with_name(dst.name + ".tmp")
    shutil.move(str(src), str(tmp))
    os.replace(tmp, dst)


def _encrypt_file(src: Path, dst: Path, password: str) -> None:
    tmp = dst.with_name(dst.name + ".tmp")
    tmp.write_bytes(encrypt_bytes(src.read_bytes(), password))
    os.replace(tmp, dst)


def rotate(folder: Path, kind: str, keep: int) -> list[Path]:
    """Удаляет старые архивы этого типа сверх keep. Файлы других имён и типов не трогает."""
    if not folder.is_dir():
        return []
    matches = []
    for path in folder.iterdir():
        m = ARCHIVE_RE.match(path.name)
        if m and m.group(1) == kind and path.is_file():
            matches.append((m.group(2), path))
    matches.sort(key=lambda item: item[0], reverse=True)
    removed = []
    for _stamp, path in matches[max(1, keep):]:
        path.unlink()
        removed.append(path)
    return removed


@dataclass
class BackupInfo:
    kind: str
    path: Path
    size: int
    created: dt.datetime


def list_backups(s: BackupSettings) -> list[BackupInfo]:
    root = resolved_root(s)
    items: list[BackupInfo] = []
    for kind in KINDS:
        folder = root / kind
        if not folder.is_dir():
            continue
        for path in folder.iterdir():
            m = ARCHIVE_RE.match(path.name)
            if m and m.group(1) == kind and path.is_file():
                items.append(BackupInfo(kind, path, path.stat().st_size,
                                        dt.datetime.strptime(m.group(2), "%Y%m%d_%H%M%S")))
    items.sort(key=lambda item: item.created, reverse=True)
    return items


# ---------- создание бэкапа ----------

@dataclass
class BackupResult:
    kind: str
    path: Path
    size: int
    verify_ok: Optional[bool] = None
    verify_message: str = ""
    warnings: list[str] = field(default_factory=list)


def _work_dir() -> Path:
    base = config.user_data_dir()
    base.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix="backup_work_", dir=str(base)))
    try:
        os.chmod(work, 0o700)   # на Windows права POSIX не применяются, это не ошибка
    except OSError:
        pass
    return work


@contextmanager
def backup_lock() -> Iterator[None]:
    """Общий замок бэкапов: ручной запуск и планировщик не работают одновременно.
    Файл создаётся с O_EXCL (одинаково на всех ОС). Замок старше LOCK_STALE_SECONDS считается брошенным."""
    path = config.user_data_dir() / LOCK_NAME
    path.parent.mkdir(parents=True, exist_ok=True)
    acquired = False
    for _attempt in range(2):
        try:
            fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        except FileExistsError:
            try:
                age = time.time() - path.stat().st_mtime
            except FileNotFoundError:
                continue
            if age < LOCK_STALE_SECONDS:
                raise BackupBusyError("Бэкап уже выполняется (в этой программе или в другом процессе)")
            path.unlink(missing_ok=True)
            continue
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(f"{os.getpid()} {dt.datetime.now().isoformat(timespec='seconds')}\n")
        acquired = True
        break
    if not acquired:
        raise BackupError("Не удалось занять замок бэкапа, повторите позже")
    try:
        yield
    finally:
        path.unlink(missing_ok=True)


def is_due(kind: str, s: BackupSettings, today: Optional[dt.date] = None) -> bool:
    today = today or dt.date.today()
    if kind == "daily":
        return True
    if kind == "weekly":
        return today.weekday() == s.weekly_day
    return today.day == min(s.monthly_day, 28)


def make_backup(kind: str, s: BackupSettings, password: str) -> BackupResult:
    """Создаёт архив типа kind. Вызывать только после проверки настроек (validate_settings)."""
    with backup_lock():
        return _make_backup(kind, s, password)


def _make_backup(kind: str, s: BackupSettings, password: str) -> BackupResult:
    if kind not in KINDS:
        raise BackupError(f"Неизвестный тип бэкапа: {kind}")
    errors = validate_settings(s)
    if errors:
        raise BackupError("; ".join(errors.values()))
    if s.encrypt and not password:
        raise BackupError("Включено шифрование, но пароль не задан")

    root = resolved_root(s)
    target = root / kind
    target.mkdir(parents=True, exist_ok=True)
    stamp = dt.datetime.now().strftime("%Y%m%d_%H%M%S")
    db_name = backup_target()["database"]
    keep = s.keep_daily if kind == "daily" else s.keep_weekly if kind == "weekly" else s.keep_monthly
    work = _work_dir()
    try:
        sql = work / f"{db_name}.sql"
        conn = open_backup_connection()
        try:
            dbdump.dump_database(conn, db_name, sql)
        except dbdump.DumpError as exc:
            raise BackupError(f"Дамп базы не создан: {exc}") from exc
        except Exception as exc:  # ошибки подключения и прав драйвера MySQL
            raise BackupError(f"Дамп базы не создан: {exc}") from exc
        finally:
            conn.close()

        files_base = None
        if kind != "daily" and s.include_files:
            if not s.project_dir or not Path(s.project_dir).is_dir():
                raise BackupError("Папка файлов проекта не найдена (настройки бэкапа)")
            files_base = Path(s.project_dir)
        plain_zip = work / f"{kind}_{stamp}.zip"
        build_zip(plain_zip, sql, db_name, files_base, skip=root)

        if s.encrypt:
            dest = target / f"{kind}_{stamp}.zip.enc"
            _encrypt_file(plain_zip, dest, password)
        else:
            dest = target / f"{kind}_{stamp}.zip"
            _move_into_place(plain_zip, dest)

        result = BackupResult(kind=kind, path=dest, size=dest.stat().st_size)
        log.info("Создан бэкап %s (%s), %.1f МБ", kind, dest.name, result.size / 1048576)

        removed = rotate(target, kind, keep)
        if removed:
            log.info("Удалено старых копий: %d", len(removed))

        if s.copy_dir:
            try:
                copy_folder = Path(s.copy_dir).expanduser() / kind
                copy_folder.mkdir(parents=True, exist_ok=True)
                shutil.copy2(dest, copy_folder / dest.name)
                rotate(copy_folder, kind, keep)
            except OSError as exc:
                result.warnings.append(f"Дополнительная копия не сохранена: {exc}")
                log.warning("Не удалось сохранить дополнительную копию", exc_info=True)

        if s.verify_after and os.getenv("LP_BACKUP_VERIFY_USER"):
            from backup_verify import verify_from_environment
            verified = verify_from_environment(sql)
            result.verify_ok = verified.ok
            result.verify_message = verified.message
            if not verified.ok:
                result.warnings.extend(verified.problems[:10] or [verified.message])
        return result
    finally:
        shutil.rmtree(work, ignore_errors=True)


# ---------- восстановление ----------

def restore_archive(path: Path, password: str, *, yes: bool = False) -> str:
    """Без yes возвращает план и ничего не меняет. С yes загружает дамп в базу LP_DB_NAME (данные заменяются)."""
    path = Path(path)
    if not path.is_file():
        raise BackupError("Файл архива не найден")
    work = _work_dir()
    try:
        if path.name.endswith(".enc"):
            if not password:
                raise BackupError("Архив зашифрован: укажите пароль")
            blob = decrypt_bytes(path.read_bytes(), password)
            archive_path = work / "archive.zip"
            archive_path.write_bytes(blob)
        else:
            archive_path = path
        with zipfile.ZipFile(archive_path) as archive:
            names = archive.namelist()
            sql_names = [n for n in names if n.endswith(".sql")]
            if len(sql_names) != 1:
                raise BackupError("В архиве должен быть ровно один файл дампа .sql")
            sql_name = sql_names[0]
            sql_path = work / "dump.sql"
            with archive.open(sql_name) as src, open(sql_path, "wb") as dst:
                shutil.copyfileobj(src, dst)
        db_name = backup_target()["database"]
        plan = (f"Архив: {path.name}\nДамп: {sql_name}\nЦелевая база: {db_name}\n"
                f"Файлов проекта в архиве: {sum(1 for n in names if n.startswith('files/'))}\n")
        if not yes:
            return plan + "Данные не изменены. Для восстановления повторите с подтверждением (--yes)."
        with backup_lock():
            conn = open_backup_connection()
            try:
                dbdump.restore_dump(conn, db_name, sql_path)
            except dbdump.DumpError as exc:
                raise BackupError(f"восстановление: {exc}") from exc
            finally:
                conn.close()
        log.info("Восстановлена база %s из архива %s", db_name, path.name)
        return plan + "Восстановление выполнено."
    finally:
        shutil.rmtree(work, ignore_errors=True)
