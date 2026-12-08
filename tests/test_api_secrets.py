import unittest
from unittest.mock import patch

import api


class ApiSecretTests(unittest.TestCase):
    @patch.object(api, "set_setting")
    @patch.object(api, "_encrypt_api_key", return_value="dpapi:v1:encrypted")
    def test_api_key_is_encrypted_before_persistence(self, encrypt, set_setting):
        api.set_openweather_key("secret-key")

        encrypt.assert_called_once_with("secret-key")
        set_setting.assert_called_once_with("openweather_key", "dpapi:v1:encrypted")

    @patch.object(api, "get_setting", return_value="dpapi:v1:encrypted")
    @patch.object(api, "_decrypt_api_key", return_value="secret-key")
    def test_api_key_is_decrypted_when_read(self, decrypt, _get_setting):
        self.assertEqual(api.get_openweather_key(), "secret-key")
        decrypt.assert_called_once_with("dpapi:v1:encrypted")

    @patch.object(api, "set_openweather_key")
    @patch.object(api, "get_setting", return_value="legacy-plaintext")
    def test_legacy_plaintext_key_is_migrated(self, _get_setting, set_key):
        self.assertEqual(api.get_openweather_key(), "legacy-plaintext")
        set_key.assert_called_once_with("legacy-plaintext")

    @patch.object(api, "get_setting", return_value="")
    def test_empty_setting_uses_environment_key(self, _get_setting):
        with patch.object(api, "OPENWEATHER_KEY", "environment-key"):
            self.assertEqual(api.get_openweather_key(), "environment-key")

    @patch.object(api, "set_setting")
    @patch.object(api, "get_setting", return_value="dpapi:v1:corrupted")
    @patch.object(api, "_decrypt_api_key", side_effect=ValueError("cannot decrypt"))
    def test_unreadable_protected_key_is_reset(self, _decrypt, _get_setting, set_setting):
        self.assertEqual(api.get_openweather_key(), "")
        set_setting.assert_called_once_with("openweather_key", "")


if __name__ == "__main__":
    unittest.main()
