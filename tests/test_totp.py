import os
import unittest
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication

import security
import services
from connection import AuditRepo, UserRepo
from main import TotpDialog
from services import LoginChallenge, Session, ServiceError


RFC_SECRET = "GEZDGNBVGY3TQOJQGEZDGNBVGY3TQOJQ"


class TotpAlgorithmTests(unittest.TestCase):
    def test_rfc6238_sha1_six_digit_code(self):
        self.assertEqual(security.code_for_step(RFC_SECRET, 1), "287082")

    def test_code_accepts_current_and_adjacent_period(self):
        self.assertEqual(security.matching_step(RFC_SECRET, "287082", now=59), 1)

    def test_invalid_or_expired_code_is_rejected(self):
        self.assertIsNone(security.matching_step(RFC_SECRET, "12x456", now=59))
        self.assertIsNone(security.matching_step(RFC_SECRET, "000000", now=59))
        self.assertIsNone(security.matching_step("invalid!", "287082", now=59))

    def test_provisioning_uri_contains_encoded_account_and_totp_parameters(self):
        uri = security.provisioning_uri(RFC_SECRET, "user@example.com", "Legends of Parma")
        self.assertEqual(
            uri,
            "otpauth://totp/Legends%20of%20Parma%3Auser%40example.com"
            "?secret=GEZDGNBVGY3TQOJQGEZDGNBVGY3TQOJQ&issuer=Legends+of+Parma"
            "&algorithm=SHA1&digits=6&period=30",
        )


class TotpQrDialogTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_first_login_displays_qr_and_manual_key(self):
        challenge = LoginChallenge(
            Session(17, "testuser", "Test User", services.ROLE_USER),
            False,
        )
        dialog = TotpDialog(challenge, None)
        try:
            self.assertFalse(dialog.ui.lbl_qr.pixmap().isNull())
            self.assertEqual(dialog.ui.lbl_secret.text(), dialog._secret)
            self.assertTrue(dialog.ui.lbl_qr.isVisibleTo(dialog))
        finally:
            dialog.close()


class TwoFactorFlowTests(unittest.TestCase):
    def setUp(self):
        services.set_session(None)
        self.session = Session(17, "testuser", "Test User", services.ROLE_USER)

    def tearDown(self):
        services.set_session(None)

    def test_password_authentication_does_not_create_session_or_log_success(self):
        user = {
            "id": 17,
            "login": "testuser",
            "name": "Test User",
            "role": services.ROLE_USER,
            "is_blocked": False,
            "password_hash": "hash",
            "totp_enabled": False,
        }
        with (
            patch.object(AuditRepo, "login_lock_remaining", return_value=0),
            patch.object(UserRepo, "find_by_login", return_value=user),
            patch.object(services, "check_password", return_value=True),
            patch.object(AuditRepo, "log") as log_audit,
        ):
            challenge = services.authenticate("testuser", "password")

        self.assertIsInstance(challenge, LoginChallenge)
        self.assertFalse(challenge.totp_enabled)
        self.assertIsNone(services.get_session())
        log_audit.assert_not_called()

    @patch("security.time.time", return_value=59)
    def test_first_login_enrolls_totp_before_creating_session(self, _time):
        challenge = LoginChallenge(self.session, False)
        record = {
            "id": 17,
            "login": "testuser",
            "name": "Test User",
            "role": services.ROLE_USER,
            "is_blocked": False,
            "totp_secret": None,
            "totp_enabled": False,
            "totp_last_step": None,
        }
        with (
            patch.object(AuditRepo, "login_lock_remaining", return_value=0),
            patch.object(UserRepo, "get_totp", return_value=record),
            patch.object(UserRepo, "enable_totp") as enable_totp,
            patch.object(services, "protect_secret", return_value="dpapi:v1:encrypted"),
            patch.object(AuditRepo, "log") as log_audit,
        ):
            result = services.complete_two_factor_login(
                challenge, security.code_for_step(RFC_SECRET, 1), RFC_SECRET
            )

        self.assertEqual(result, self.session)
        self.assertIs(services.get_session(), result)
        enable_totp.assert_called_once_with(17, "dpapi:v1:encrypted", 1)
        self.assertEqual(log_audit.call_args_list[-1].args[:2], ("Вход", "Успех"))

    @patch("security.time.time", return_value=59)
    def test_invalid_code_does_not_enroll_or_create_session(self, _time):
        challenge = LoginChallenge(self.session, False)
        record = {
            "id": 17,
            "login": "testuser",
            "name": "Test User",
            "role": services.ROLE_USER,
            "is_blocked": False,
            "totp_secret": None,
            "totp_enabled": False,
            "totp_last_step": None,
        }
        with (
            patch.object(AuditRepo, "login_lock_remaining", return_value=0),
            patch.object(UserRepo, "get_totp", return_value=record),
            patch.object(UserRepo, "enable_totp") as enable_totp,
            patch.object(AuditRepo, "log") as log_audit,
        ):
            with self.assertRaises(ServiceError):
                services.complete_two_factor_login(challenge, "000000", RFC_SECRET)

        enable_totp.assert_not_called()
        self.assertIsNone(services.get_session())
        self.assertEqual(log_audit.call_args.args[:2], ("Вход", "Ошибка"))

    def test_account_blocked_after_password_step_cannot_finish_login(self):
        challenge = LoginChallenge(self.session, False)
        record = {
            "id": 17,
            "login": "testuser",
            "name": "Test User",
            "role": services.ROLE_USER,
            "is_blocked": True,
            "totp_secret": None,
            "totp_enabled": False,
            "totp_last_step": None,
        }
        with (
            patch.object(AuditRepo, "login_lock_remaining", return_value=0),
            patch.object(UserRepo, "get_totp", return_value=record),
            patch.object(AuditRepo, "log"),
        ):
            with self.assertRaises(ServiceError):
                services.complete_two_factor_login(challenge, "000000", RFC_SECRET)

        self.assertIsNone(services.get_session())

    @patch("security.time.time", return_value=59)
    def test_existing_totp_login_rejects_replayed_step(self, _time):
        challenge = LoginChallenge(self.session, True)
        record = {
            "id": 17,
            "login": "testuser",
            "name": "Test User",
            "role": services.ROLE_USER,
            "is_blocked": False,
            "totp_secret": "dpapi:v1:encrypted",
            "totp_enabled": True,
            "totp_last_step": 1,
        }
        with (
            patch.object(AuditRepo, "login_lock_remaining", return_value=0),
            patch.object(UserRepo, "get_totp", return_value=record),
            patch.object(services, "unprotect_secret", return_value=RFC_SECRET),
            patch.object(UserRepo, "consume_totp_step") as consume,
            patch.object(AuditRepo, "log") as log_audit,
        ):
            with self.assertRaises(ServiceError):
                services.complete_two_factor_login(
                    challenge, security.code_for_step(RFC_SECRET, 1)
                )

        consume.assert_not_called()
        self.assertIsNone(services.get_session())
        self.assertEqual(log_audit.call_args.args[:2], ("Вход", "Ошибка"))

    @patch("security.time.time", return_value=59)
    def test_existing_totp_login_consumes_code_once(self, _time):
        challenge = LoginChallenge(self.session, True)
        record = {
            "id": 17,
            "login": "testuser",
            "name": "Test User",
            "role": services.ROLE_USER,
            "is_blocked": False,
            "totp_secret": "dpapi:v1:encrypted",
            "totp_enabled": True,
            "totp_last_step": None,
        }
        with (
            patch.object(AuditRepo, "login_lock_remaining", return_value=0),
            patch.object(UserRepo, "get_totp", return_value=record),
            patch.object(services, "unprotect_secret", return_value=RFC_SECRET),
            patch.object(UserRepo, "consume_totp_step", return_value=True) as consume,
            patch.object(AuditRepo, "log") as log_audit,
        ):
            result = services.complete_two_factor_login(
                challenge, security.code_for_step(RFC_SECRET, 1)
            )

        self.assertEqual(result, self.session)
        consume.assert_called_once_with(17, 1)
        self.assertIs(services.get_session(), result)
        self.assertEqual(log_audit.call_args_list[-1].args[:2], ("Вход", "Успех"))


if __name__ == "__main__":
    unittest.main()
