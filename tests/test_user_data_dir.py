import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import config


class UserDataDirTests(unittest.TestCase):
    """Пути берутся из библиотеки platformdirs: одна реализация для Windows, Linux и macOS."""

    def test_data_dir_is_app_folder_from_platformdirs(self):
        from platformdirs import user_data_dir

        self.assertEqual(config.user_data_dir(), Path(user_data_dir("LegendsParma", appauthor=False, roaming=False)))
        self.assertEqual(config.user_data_dir().name, "LegendsParma")

    def test_config_dir_is_app_folder_from_platformdirs(self):
        from platformdirs import user_config_dir

        self.assertEqual(config.user_config_path(), Path(user_config_dir("LegendsParma", appauthor=False, roaming=False)))

    def test_xdg_data_home_is_respected_on_posix(self):
        if os.name != "posix" or os.uname().sysname == "Darwin":
            self.skipTest("XDG_DATA_HOME действует только в Linux")
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, {"XDG_DATA_HOME": tmp}):
            self.assertEqual(config.user_data_dir(), Path(tmp) / "LegendsParma")


if __name__ == "__main__":
    unittest.main()
