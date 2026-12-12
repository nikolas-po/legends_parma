import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import security


class LocalSecretTests(unittest.TestCase):
    def setUp(self):
        self._dir = tempfile.TemporaryDirectory()
        self.key_file = Path(self._dir.name) / "keys" / "secret.key"
        self._env = patch.dict(os.environ, {"LP_SECRET_KEY_FILE": str(self.key_file)})
        self._env.start()

    def tearDown(self):
        self._env.stop()
        self._dir.cleanup()

    def test_roundtrip_uses_local_prefix_and_restores_value(self):
        sealed = security.protect_secret("ключ-OpenWeather-123")
        self.assertTrue(sealed.startswith(security.LOCAL_SECRET_PREFIX))
        self.assertEqual(security.unprotect_secret(sealed), "ключ-OpenWeather-123")

    def test_tampered_value_is_rejected(self):
        sealed = security.protect_secret("secret")
        tampered = sealed[:-4] + ("AAAA" if not sealed.endswith("AAAA") else "BBBB")
        with self.assertRaises(ValueError):
            security.unprotect_secret(tampered)


if __name__ == "__main__":
    unittest.main()
