import os
import unittest
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


import security
import services
from connection import AuditRepo, UserRepo
from services import LoginChallenge, Session, ServiceError


RFC_SECRET = "GEZDGNBVGY3TQOJQGEZDGNBVGY3TQOJQ"


class TotpAlgorithmTests(unittest.TestCase):
    def test_rfc6238_sha1_six_digit_code(self):
        self.assertEqual(security.code_for_step(RFC_SECRET, 1), "287082")

    def test_invalid_or_expired_code_is_rejected(self):
        self.assertIsNone(security.matching_step(RFC_SECRET, "12x456", now=59))
        self.assertIsNone(security.matching_step(RFC_SECRET, "000000", now=59))
        self.assertIsNone(security.matching_step("invalid!", "287082", now=59))



class TwoFactorFlowTests(unittest.TestCase):
    def setUp(self):
        services.set_session(None)
        self.session = Session(17, "testuser", "Test User", services.ROLE_USER)

    def tearDown(self):
        services.set_session(None)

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
            patch.object(services, "protect_secret", return_value="local:v1:encrypted"),
            patch.object(AuditRepo, "log") as log_audit,
        ):
            result = services.complete_two_factor_login(
                challenge, security.code_for_step(RFC_SECRET, 1), RFC_SECRET
            )

        self.assertEqual(result, self.session)
        self.assertIs(services.get_session(), result)
        enable_totp.assert_called_once_with(17, "local:v1:encrypted", 1)
        self.assertEqual(log_audit.call_args_list[-1].args[:2], ("Вход", "Успех"))

    @patch("security.time.time", return_value=59)
    def test_existing_totp_login_rejects_replayed_step(self, _time):
        challenge = LoginChallenge(self.session, True)
        record = {
            "id": 17,
            "login": "testuser",
            "name": "Test User",
            "role": services.ROLE_USER,
            "is_blocked": False,
            "totp_secret": "local:v1:encrypted",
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


if __name__ == "__main__":
    unittest.main()
