import logging
import json
import tempfile
import unittest
from logging.handlers import RotatingFileHandler
from pathlib import Path
from unittest.mock import patch

import main


class LoggingConfigurationTests(unittest.TestCase):
    def test_application_log_uses_bounded_rotation(self):
        root = logging.getLogger()
        original_handlers = root.handlers[:]
        root.handlers = []
        try:
            with tempfile.TemporaryDirectory() as directory:
                with patch.object(main, "DATA_DIR", Path(directory)):
                    main.setup_logging()
                handlers = root.handlers[:]
                rotating = [handler for handler in handlers if isinstance(handler, RotatingFileHandler)]
                self.assertEqual(len(rotating), 1)
                self.assertEqual(rotating[0].maxBytes, 5 * 1024 * 1024)
                self.assertEqual(rotating[0].backupCount, 3)
                self.assertTrue(Path(rotating[0].baseFilename).is_file())
                self.assertIsInstance(rotating[0].formatter, main.JsonLogFormatter)
                for handler in handlers:
                    handler.close()
        finally:
            root.handlers = original_handlers

    def test_json_log_masks_secrets_and_keeps_structured_fields(self):
        record = logging.LogRecord(
            "legends_parma.api", logging.WARNING, __file__, 10,
            "api_key=%s password=%s", ("secret-key", "private-pass"), None,
        )
        main.SensitiveDataFilter().filter(record)
        payload = json.loads(main.JsonLogFormatter().format(record))

        self.assertEqual(payload["level"], "WARNING")
        self.assertEqual(payload["logger"], "legends_parma.api")
        self.assertIn("api_key=[REDACTED]", payload["message"])
        self.assertIn("password=[REDACTED]", payload["message"])
        self.assertNotIn("secret-key", payload["message"])
        self.assertNotIn("private-pass", payload["message"])


if __name__ == "__main__":
    unittest.main()


class LogLevelConfigurationTests(unittest.TestCase):
    def test_level_comes_from_environment_and_unknown_value_falls_back_to_info(self):
        self.assertEqual(main.resolve_log_level("debug"), logging.DEBUG)
        self.assertEqual(main.resolve_log_level(" WARNING "), logging.WARNING)
        self.assertEqual(main.resolve_log_level("ERROR"), logging.ERROR)
        self.assertEqual(main.resolve_log_level("TRACE"), logging.INFO)
        self.assertEqual(main.resolve_log_level(None), logging.INFO)
