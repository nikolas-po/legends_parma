"""Бэкапы на Python (backups.py): шифрование, ротация, замок, план восстановления и полный цикл на MySQL.

Тесты без БД запускаются всегда. Полный цикл (дамп, архив, восстановление) требует LP_INTEGRATION_DB=1
и работающего сервера с базой LP_DB_NAME; база и учётная запись берутся из окружения, как у приложения.
"""
import hashlib
import os
import sys
import tempfile
import time
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import backups  # noqa: E402
import config  # noqa: E402

RUN_DB = os.getenv("LP_INTEGRATION_DB") == "1"


class EncryptionTests(unittest.TestCase):
    def test_argon2_round_trip_and_wrong_password(self):
        blob = backups.encrypt_bytes(b"data", "секрет")
        self.assertTrue(blob.startswith(backups.MAGIC_V2))
        self.assertEqual(backups.decrypt_bytes(blob, "секрет"), b"data")
        with self.assertRaises(backups.BackupError):
            backups.decrypt_bytes(blob, "другой")

    def test_tampered_header_is_rejected(self):
        blob = bytearray(backups.encrypt_bytes(b"data", "секрет"))
        blob[len(backups.MAGIC_V2)] ^= 0x01        # параметры Argon2 защищены как AAD
        with self.assertRaises(backups.BackupError):
            backups.decrypt_bytes(bytes(blob), "секрет")

    def test_legacy_lpbk1_archives_still_open(self):
        from cryptography.hazmat.primitives.ciphers.aead import AESGCM

        salt, nonce = os.urandom(16), os.urandom(12)
        key = hashlib.pbkdf2_hmac("sha256", "старый".encode("utf-8"), salt, backups.PBKDF2_ITERATIONS, dklen=32)
        sealed = AESGCM(key).encrypt(nonce, b"legacy", backups.MAGIC_V1)
        blob = backups.MAGIC_V1 + salt + nonce + sealed
        self.assertEqual(backups.decrypt_bytes(blob, "старый"), b"legacy")

    def test_not_an_archive(self):
        with self.assertRaises(backups.BackupError):
            backups.decrypt_bytes(b"plain text", "x")


class RotationTests(unittest.TestCase):
    def test_keeps_newest_and_ignores_other_names(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            for stamp in ("20260101_010000", "20260102_010000", "20260103_010000"):
                (folder / f"daily_{stamp}.zip").write_bytes(b"x")
            (folder / "notes.txt").write_text("keep me")
            removed = backups.rotate(folder, "daily", 2)
            self.assertEqual([p.name for p in removed], ["daily_20260101_010000.zip"])
            self.assertTrue((folder / "notes.txt").exists())
            self.assertTrue((folder / "daily_20260103_010000.zip").exists())

    def test_never_deletes_the_last_archive(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            (folder / "weekly_20260101_010000.zip").write_bytes(b"x")
            self.assertEqual(backups.rotate(folder, "weekly", 0), [])
            self.assertTrue((folder / "weekly_20260101_010000.zip").exists())


class LockAndPlanTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        patcher = patch.object(config, "user_data_dir", return_value=Path(self._tmp.name))
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_fresh_lock_blocks_second_backup(self):
        lock = Path(self._tmp.name) / backups.LOCK_NAME
        lock.write_text("1 now\n")
        s = backups.BackupSettings(root=self._tmp.name, encrypt=False)
        with self.assertRaises(backups.BackupBusyError):
            backups.make_backup("daily", s, "")
        self.assertTrue(lock.exists(), "чужой замок не должен удаляться")

    def test_stale_lock_is_taken_over(self):
        lock = Path(self._tmp.name) / backups.LOCK_NAME
        lock.write_text("1 old\n")
        old = time.time() - backups.LOCK_STALE_SECONDS - 60
        os.utime(lock, (old, old))
        with backups.backup_lock():
            self.assertTrue(lock.exists())
        self.assertFalse(lock.exists())

    def test_archive_moves_into_destination_folder(self):
        # рабочая папка и папка бэкапов могут быть на разных дисках: перенос не должен зависеть от раздела
        src_dir = Path(self._tmp.name) / "work"
        dst_dir = Path(self._tmp.name) / "target"
        src_dir.mkdir()
        dst_dir.mkdir()
        src = src_dir / "daily_20260101_010000.zip"
        src.write_bytes(b"archive")
        dst = dst_dir / "daily_20260101_010000.zip"
        backups._move_into_place(src, dst)
        self.assertEqual(dst.read_bytes(), b"archive")
        self.assertFalse(src.exists())
        self.assertFalse((dst_dir / (dst.name + ".tmp")).exists())

    def test_restore_without_confirmation_changes_nothing(self):
        archive = Path(self._tmp.name) / "daily_20260101_010000.zip"
        with zipfile.ZipFile(archive, "w") as zf:
            zf.writestr("legends_parma.sql", "CREATE TABLE t (id INT);\n")
        with patch.object(backups, "open_backup_connection") as opener:
            plan = backups.restore_archive(archive, "")
        opener.assert_not_called()
        self.assertIn("Данные не изменены", plan)

    def test_archive_without_single_sql_is_rejected(self):
        archive = Path(self._tmp.name) / "daily_20260101_010000.zip"
        with zipfile.ZipFile(archive, "w") as zf:
            zf.writestr("a.sql", "")
            zf.writestr("b.sql", "")
        with self.assertRaises(backups.BackupError):
            backups.restore_archive(archive, "")

    def test_encrypted_backup_needs_password(self):
        s = backups.BackupSettings(root=self._tmp.name, encrypt=True)
        with self.assertRaises(backups.BackupError):
            backups.make_backup("daily", s, "")


@unittest.skipUnless(RUN_DB, "интеграционный тест: задайте LP_INTEGRATION_DB=1 (нужен MySQL и LP_DB_NAME)")
class FullCycleTests(unittest.TestCase):
    """Полный цикл: дамп → архив (с шифрованием и без) → проверка → восстановление в эту же базу."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        data_patch = patch.object(config, "user_data_dir", return_value=Path(self._tmp.name))
        data_patch.start()
        self.addCleanup(data_patch.stop)

    def _settings(self, **extra):
        values = dict(root=self._tmp.name, encrypt=False, verify_after=False,
                      keep_daily=2, keep_weekly=2, keep_monthly=2)
        values.update(extra)
        return backups.BackupSettings(**values)

    def test_plain_backup_restores_into_same_database(self):
        result = backups.make_backup("daily", self._settings(), "")
        self.assertTrue(result.path.name.endswith(".zip"))
        with zipfile.ZipFile(result.path) as zf:
            self.assertEqual(len([n for n in zf.namelist() if n.endswith(".sql")]), 1)
        message = backups.restore_archive(result.path, "", yes=True)
        self.assertIn("Восстановление выполнено", message)

    def test_encrypted_backup_restores_with_password(self):
        s = self._settings(encrypt=True)
        result = backups.make_backup("daily", s, "пароль-тест")
        self.assertTrue(result.path.name.endswith(".zip.enc"))
        self.assertNotIn(b"PK\x03\x04", result.path.read_bytes()[:4], "архив не должен быть открытым zip")
        with self.assertRaises(backups.BackupError):
            backups.restore_archive(result.path, "неверный", yes=True)
        backups.restore_archive(result.path, "пароль-тест", yes=True)

    def test_verify_after_backup_reports_success(self):
        if not os.getenv("LP_BACKUP_VERIFY_USER"):
            self.skipTest("нужны LP_BACKUP_VERIFY_USER и LP_BACKUP_VERIFY_PASSWORD")
        result = backups.make_backup("daily", self._settings(verify_after=True), "")
        self.assertIs(result.verify_ok, True, result.verify_message)


if __name__ == "__main__":
    unittest.main()
