import unittest
from unittest.mock import patch

import api


class ApiSecretTests(unittest.TestCase):
    @patch.object(api, "set_setting")
    @patch.object(api, "_encrypt_api_key", return_value="local:v1:encrypted")
    def test_api_key_is_encrypted_before_persistence(self, encrypt, set_setting):
        api.set_openweather_key("secret-key")

        encrypt.assert_called_once_with("secret-key")
        set_setting.assert_called_once_with("openweather_key", "local:v1:encrypted")

    @patch.object(api, "set_openweather_key")
    @patch.object(api, "get_setting", return_value="legacy-plaintext")
    def test_legacy_plaintext_key_is_migrated(self, _get_setting, set_key):
        self.assertEqual(api.get_openweather_key(), "legacy-plaintext")
        set_key.assert_called_once_with("legacy-plaintext")


if __name__ == "__main__":
    unittest.main()
