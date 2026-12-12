"""Расписание бэкапов внутри программы: одинаково на Windows, Linux и macOS (без schtasks и cron).

Расписание выполняет программа: фоновым потоком в окне или командой «--scheduler» (без окна).
Проверка идёт каждые CHECK_INTERVAL_SECONDS секунд. Для каждого вида копии (ежедневная, еженедельная,
ежемесячная) выполняется не более одного запуска на последнее плановое время. Если программа была
выключена в момент плановой отметки, копия создаётся при ближайшей проверке после запуска.
Попытка, которая завершилась ошибкой, засчитывается: повтор — на следующем плановом времени.
"""
from __future__ import annotations

import datetime as dt
import json
import logging
import threading
from typing import Optional

import backups
import notifier
from connection import get_setting, set_setting

log = logging.getLogger("legends_parma")

CHECK_INTERVAL_SECONDS = 30
_LOOKAHEAD_DAYS = 62   # за два месяца находится любое плановое время (в том числе ежемесячное)

_stop_event = threading.Event()
_thread: Optional[threading.Thread] = None
_thread_lock = threading.Lock()


def scheduled_time(kind: str, s: backups.BackupSettings, day: dt.date) -> Optional[dt.datetime]:
    """Плановое время вида kind в указанный день или None, если в этот день запуска нет."""
    hour, minute = backups._parse_time(s.daily_time) or (22, 0)
    if kind == "weekly" and day.weekday() != s.weekly_day:
        return None
    if kind == "monthly" and day.day != min(s.monthly_day, 28):
        return None
    return dt.datetime.combine(day, dt.time(hour, minute))


def last_occurrence(kind: str, s: backups.BackupSettings, now: dt.datetime) -> Optional[dt.datetime]:
    """Ближайшее плановое время не позже now."""
    for back in range(_LOOKAHEAD_DAYS):
        when = scheduled_time(kind, s, now.date() - dt.timedelta(days=back))
        if when is not None and when <= now:
            return when
    return None


def next_occurrence(kind: str, s: backups.BackupSettings, now: dt.datetime) -> Optional[dt.datetime]:
    """Ближайшее плановое время после now."""
    for ahead in range(_LOOKAHEAD_DAYS):
        when = scheduled_time(kind, s, now.date() + dt.timedelta(days=ahead))
        if when is not None and when > now:
            return when
    return None


def load_last_runs() -> dict[str, str]:
    raw = get_setting(backups.LAST_RUNS_KEY, "")
    if not raw:
        return {}
    try:
        data = json.loads(raw)
    except ValueError:
        return {}
    return {k: v for k, v in data.items() if k in backups.KINDS and isinstance(v, str)}


def _save_last_runs(data: dict[str, str]) -> None:
    set_setting(backups.LAST_RUNS_KEY, json.dumps(data))


def record_run(kind: str, when: dt.datetime) -> None:
    data = load_last_runs()
    data[kind] = when.isoformat(timespec="seconds")
    _save_last_runs(data)


def mark_schedule_started(now: Optional[dt.datetime] = None) -> None:
    """Вызывается при включении расписания: запуски до этого момента не догоняются."""
    now = now or dt.datetime.now()
    _save_last_runs({kind: now.isoformat(timespec="seconds") for kind in backups.KINDS})


def due_kinds(s: backups.BackupSettings, now: dt.datetime, last_runs: dict[str, str]) -> list[str]:
    due = []
    for kind in backups.KINDS:
        occurrence = last_occurrence(kind, s, now)
        if occurrence is None:
            continue
        raw = last_runs.get(kind)
        last = dt.datetime.fromisoformat(raw) if raw else None
        if last is None or last < occurrence:
            due.append(kind)
    return due


def next_runs_text(s: backups.BackupSettings, now: Optional[dt.datetime] = None) -> list[str]:
    now = now or dt.datetime.now()
    lines = []
    for kind in backups.KINDS:
        when = next_occurrence(kind, s, now)
        if when is not None:
            lines.append(f"{backups.KIND_LABELS[kind]}: {when:%d.%m.%Y %H:%M}")
    return lines


def on_settings_saved(was_enabled: bool, s: backups.BackupSettings) -> None:
    """Включение расписания запоминает текущий момент как отправную точку (без немедленного запуска)."""
    if s.schedule_enabled and not was_enabled:
        mark_schedule_started()


def run_due(now: Optional[dt.datetime] = None) -> list[tuple[str, bool, str]]:
    """Выполняет просроченные копии. Возвращает список (вид, успех, сообщение)."""
    now = now or dt.datetime.now()
    s = backups.load_settings()
    if not s.schedule_enabled or backups.validate_settings(s):
        return []
    results: list[tuple[str, bool, str]] = []
    last_runs = load_last_runs()
    for kind in backups.KINDS:
        if kind not in last_runs:       # первый запуск расписания: отправная точка, без немедленной копии
            record_run(kind, now)
            last_runs[kind] = now.isoformat(timespec="seconds")
    for kind in due_kinds(s, now, last_runs):
        password = backups.encryption_password() if s.encrypt else ""
        try:
            result = backups.make_backup(kind, s, password)
            message = f"Создан {result.path.name}"
            if result.verify_ok is False:
                message += f"; проверка восстановления не пройдена: {result.verify_message}"
            results.append((kind, True, message))
            log.info("Расписание: бэкап %s выполнен (%s)", kind, message)
            notifier.notify_backup_result(s.telegram_chat_id, backups.KIND_LABELS[kind], True, message)
        except backups.BackupBusyError:
            log.info("Расписание: бэкап %s пропущен, другой бэкап уже выполняется", kind)
            continue   # попытка не засчитывается: повторим при следующей проверке
        except Exception as exc:  # ошибки БД, диска и драйвера
            log.error("Расписание: бэкап %s не выполнен: %s", kind, exc, exc_info=True)
            results.append((kind, False, str(exc)))
            notifier.notify_backup_result(s.telegram_chat_id, backups.KIND_LABELS[kind], False, str(exc))
        record_run(kind, now)
    return results


def _loop(stop: threading.Event, interval: int) -> None:
    while not stop.is_set():
        try:
            run_due()
        except Exception:
            log.exception("Ошибка проверки расписания бэкапов")
        stop.wait(interval)


def start_background(interval: int = CHECK_INTERVAL_SECONDS) -> None:
    """Запускает проверку расписания фоновым потоком (один поток на процесс)."""
    global _thread
    with _thread_lock:
        if _thread is not None and _thread.is_alive():
            return
        _stop_event.clear()
        _thread = threading.Thread(target=_loop, args=(_stop_event, interval),
                                   name="backup-scheduler", daemon=True)
        _thread.start()


def stop_background() -> None:
    _stop_event.set()


def run_forever(interval: int = CHECK_INTERVAL_SECONDS) -> None:
    """Режим без окна (--scheduler): работает до прерывания (Ctrl+C)."""
    _loop(threading.Event(), interval)
