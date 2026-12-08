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
                with patch.object(main, "BASE_DIR", Path(directory)):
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
