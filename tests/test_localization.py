import os
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication, QMainWindow

from localization import current_language, set_language
from ui.login_window_ui import Ui_LoginWindow
from ui.sinhr_window_ui import Ui_MainWindow as Ui_Sync
from ui_common import BaseWindow


class _LanguageTestWindow(BaseWindow):
    TAB_INDEX = None

    def __init__(self):
        super().__init__(Ui_Sync)


class LocalizationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_login_form_retranslates_between_english_and_russian(self):
        window = QMainWindow()
        ui = Ui_LoginWindow()
        try:
            set_language(self.app, "en", persist=False)
            ui.setupUi(window)
            ui.languageEn.setChecked(True)
            self.assertEqual(ui.loginsystem.text(), "Sign in")
            self.assertEqual(ui.login_lb.text(), "Username")
            self.assertEqual(ui.guest_btn.text(), "Continue as guest")
            self.assertTrue(ui.languageEn.isChecked())
            self.assertFalse(ui.languageRu.isChecked())

            set_language(self.app, "ru", persist=False)
            ui.retranslateUi(window)
            self.assertEqual(ui.loginsystem.text(), "Вход в систему")
            self.assertEqual(ui.login_lb.text(), "Логин")
            self.assertEqual(ui.guest_btn.text(), "Продолжить как гость")
        finally:
            window.close()
            set_language(self.app, "ru", persist=False)

    def test_language_can_be_changed_from_the_application_header(self):
        set_language(self.app, "en", persist=False)
        window = _LanguageTestWindow()
        try:
            self.assertTrue(window.ui.languageEn.isChecked())
            self.assertFalse(window.ui.languageRu.isChecked())
            self.assertEqual(window.ui.chkGeodata.text(), "Geodata (OSM/Overpass)")

            window.ui.languageRu.click()

            self.assertEqual(current_language(), "ru")
            self.assertEqual(window.ui.chkGeodata.text(), "Геоданные (OSM/Overpass)")
            self.assertEqual(window.ui.languageRu.text(), "RU")
            self.assertEqual(window.ui.languageEn.text(), "EN")
        finally:
            window.close()
            set_language(self.app, "ru", persist=False)


if __name__ == "__main__":
    unittest.main()
