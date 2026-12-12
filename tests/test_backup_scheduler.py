"""Расписание бэкапов (backup_scheduler.py). Настройки подменяются словарём в памяти: MySQL не нужен."""
import datetime as dt
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import backup_scheduler as bs  # noqa: E402
import backups  # noqa: E402


def _settings(**extra) -> backups.BackupSettings:
    values = dict(root="/tmp", daily_time="22:00", weekly_day=1, monthly_day=8, schedule_enabled=True,
                  encrypt=False, verify_after=False)
    values.update(extra)
    return backups.BackupSettings(**values)


class OccurrenceTests(unittest.TestCase):
    def test_daily_time_on_every_day(self):
        s = _settings(daily_time="03:30")
        self.assertEqual(bs.scheduled_time("daily", s, dt.date(2026, 12, 10)),
                         dt.datetime(2026, 12, 10, 3, 30))

    def test_weekly_only_on_chosen_weekday(self):
        s = _settings(weekly_day=1)            # вторник
        self.assertIsNotNone(bs.scheduled_time("weekly", s, dt.date(2026, 12, 8)))   # вторник
        self.assertIsNone(bs.scheduled_time("weekly", s, dt.date(2026, 12, 9)))

    def test_monthly_day_is_capped_at_28(self):
        s = _settings(monthly_day=28)
        self.assertIsNotNone(bs.scheduled_time("monthly", s, dt.date(2026, 2, 28)))
        self.assertIsNone(bs.scheduled_time("monthly", s, dt.date(2026, 2, 27)))

    def test_last_occurrence_before_now(self):
        s = _settings(daily_time="22:00")
        self.assertEqual(bs.last_occurrence("daily", s, dt.datetime(2026, 12, 10, 21, 0)),
                         dt.datetime(2026, 12, 9, 22, 0))
        self.assertEqual(bs.last_occurrence("daily", s, dt.datetime(2026, 12, 10, 23, 0)),
                         dt.datetime(2026, 12, 10, 22, 0))

    def test_next_occurrence_after_now(self):
        s = _settings(weekly_day=0)            # понедельник
        # 2026-12-10 — четверг; следующий понедельник — 2026-12-14
        self.assertEqual(bs.next_occurrence("weekly", s, dt.datetime(2026, 12, 10, 12, 0)),
                         dt.datetime(2026, 12, 14, 22, 0))


class DueTests(unittest.TestCase):
    def test_missed_run_is_due_once(self):
        s = _settings(daily_time="22:00", weekly_day=3, monthly_day=20)   # еженедельная — в четверг, ежемесячная — 20-го
        now = dt.datetime(2026, 12, 10, 9, 0)                  # выключено было в 22:00 прошлого дня
        last = {"daily": "2026-12-08T22:00:00", "weekly": "2026-12-10T00:00:00", "monthly": "2026-12-09T00:00:00"}
        self.assertEqual(bs.due_kinds(s, now, last), ["daily"])
        last["daily"] = "2026-12-09T22:00:00"                  # уже выполнено за прошлый день
        self.assertEqual(bs.due_kinds(s, now, last), [])

    def test_missing_record_counts_as_due(self):
        # run_due заранее записывает отметку для каждого вида, поэтому отсутствие записи здесь означает «не запускалось»
        s = _settings(daily_time="22:00", weekly_day=3, monthly_day=20)
        self.assertEqual(bs.due_kinds(s, dt.datetime(2026, 12, 10, 23, 0), {}), ["daily", "weekly", "monthly"])


class _Store:
    def __init__(self):
        self.values: dict[str, str] = {}

    def get(self, key, default=""):
        return self.values.get(key, default)

    def set(self, key, value):
        self.values[key] = value


class RunDueTests(unittest.TestCase):
    def setUp(self):
        self.store = _Store()
        self.patches = [
            patch.object(bs, "get_setting", side_effect=self.store.get),
            patch.object(bs, "set_setting", side_effect=self.store.set),
        ]
        for p in self.patches:
            p.start()
            self.addCleanup(p.stop)

    def test_schedule_start_does_not_run_immediately(self):
        s = _settings(daily_time="22:00")
        bs.mark_schedule_started(dt.datetime(2026, 12, 10, 23, 0))
        with patch.object(bs.backups, "load_settings", return_value=s), \
                patch.object(bs.backups, "make_backup") as make:
            self.assertEqual(bs.run_due(dt.datetime(2026, 12, 10, 23, 5)), [])
        make.assert_not_called()

    def test_due_backup_runs_once_and_is_recorded(self):
        s = _settings(daily_time="22:00")
        self.store.values[backups.LAST_RUNS_KEY] = '{"daily": "2026-12-08T22:00:00"}'
        fake = SimpleNamespace(path=Path("/tmp/daily_20261210_220000.zip"), verify_ok=None,
                               verify_message="", warnings=[])
        with patch.object(bs.backups, "load_settings", return_value=s), \
                patch.object(bs.backups, "make_backup", return_value=fake) as make:
            first = bs.run_due(dt.datetime(2026, 12, 10, 22, 30))
            second = bs.run_due(dt.datetime(2026, 12, 10, 22, 31))
        self.assertEqual([kind for kind, ok, _ in first], ["daily"])
        self.assertTrue(first[0][1])
        self.assertEqual(second, [])
        self.assertEqual(make.call_count, 1)

    def test_busy_lock_does_not_count_as_a_run(self):
        s = _settings(daily_time="22:00")
        self.store.values[backups.LAST_RUNS_KEY] = '{"daily": "2026-12-08T22:00:00"}'
        with patch.object(bs.backups, "load_settings", return_value=s), \
                patch.object(bs.backups, "make_backup", side_effect=backups.BackupBusyError("занят")):
            self.assertEqual(bs.run_due(dt.datetime(2026, 12, 10, 22, 30)), [])
        self.assertEqual(bs.load_last_runs().get("daily"), "2026-12-08T22:00:00")

    def test_failed_run_is_reported_and_counted(self):
        s = _settings(daily_time="22:00")
        self.store.values[backups.LAST_RUNS_KEY] = '{"daily": "2026-12-08T22:00:00"}'
        with patch.object(bs.backups, "load_settings", return_value=s), \
                patch.object(bs.backups, "make_backup", side_effect=backups.BackupError("диск полон")):
            results = bs.run_due(dt.datetime(2026, 12, 10, 22, 30))
        self.assertEqual(results, [("daily", False, "диск полон")])
        self.assertEqual(bs.load_last_runs().get("daily"), "2026-12-10T22:30:00")

    def test_disabled_schedule_does_nothing(self):
        s = _settings(schedule_enabled=False)
        with patch.object(bs.backups, "load_settings", return_value=s), \
                patch.object(bs.backups, "make_backup") as make:
            self.assertEqual(bs.run_due(dt.datetime(2026, 12, 10, 23, 0)), [])
        make.assert_not_called()


if __name__ == "__main__":
    unittest.main()
