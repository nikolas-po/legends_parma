import unittest
from unittest.mock import patch

import main


class ChangeSyncDoneTests(unittest.TestCase):
    def setUp(self):
        self.sync = main.ChangeSync.__new__(main.ChangeSync)
        self.sync._busy = True
        add = patch.object(main.NotificationRepo, "add")
        self.add = add.start()
        self.addCleanup(add.stop)
        no_window = patch.object(main.QApplication, "activeWindow", return_value=None)
        no_window.start()
        self.addCleanup(no_window.stop)
        info = patch.object(main, "info")
        self.info = info.start()
        self.addCleanup(info.stop)
        warn = patch.object(main, "warn")
        self.warn = warn.start()
        self.addCleanup(warn.stop)

    def _result(self, applied=0, conflicts=0, failed=0, pending=0):
        return {"applied": applied, "conflicts": conflicts, "failed": failed, "pending": pending}

    def test_applied_without_window_goes_to_journal_only(self):
        self.sync.done(self._result(applied=2), None)
        self.add.assert_called_once()
        kind, title, text = self.add.call_args.args
        self.assertEqual(kind, "Успех")
        self.assertIn("отправлено: 2", text)
        self.info.assert_not_called()

    def test_conflict_is_reported_as_warning(self):
        self.sync.done(self._result(applied=1, conflicts=1), None)
        kind, _, text = self.add.call_args.args
        self.assertEqual(kind, "Предупреждение")
        self.assertIn("отклонено", text)


if __name__ == "__main__":
    unittest.main()
