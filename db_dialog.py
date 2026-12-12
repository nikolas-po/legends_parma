"""Подключение к базе данных MySQL: параметры, проверка и сохранение (в .env; пароль — зашифрованно)."""
from __future__ import annotations

from typing import Optional

from PySide6.QtWidgets import (
    QCheckBox, QDialog, QFormLayout, QHBoxLayout, QLabel, QLineEdit, QMessageBox, QPushButton,
    QSpinBox, QVBoxLayout, QWidget,
)

import config
from connection import reset_connection_pool
from dbsetup import check_connection
from localization import tr
from ui_common import fail, info, run_async, warn

RETRY, SETTINGS, EXIT = "retry", "settings", "exit"


class DbConnectionDialog(QDialog):
    def __init__(self, parent: Optional[QWidget] = None, message: str = "") -> None:
        super().__init__(parent)
        self.setWindowTitle(tr("Подключение к базе данных"))
        self.setMinimumWidth(560)
        db = config.DB_CONFIG
        self._saved_user = str(db["user"])
        self._saved_password = str(db["password"])

        self.host = QLineEdit(str(db["host"]))
        self.host.setPlaceholderText("127.0.0.1")
        self.port = QSpinBox()
        self.port.setRange(1, 65535)
        self.port.setValue(int(db["port"]))
        self.database = QLineEdit(str(db["database"]))
        self.user = QLineEdit(self._saved_user)
        self.password = QLineEdit()
        self.password.setEchoMode(QLineEdit.EchoMode.Password)
        self.password.setPlaceholderText(
            tr("Оставьте пустым, чтобы не менять") if self._saved_password else tr("Пароль учётной записи"))
        self.remember = QCheckBox(tr("Запомнить пароль на этом компьютере (зашифрованно)"))
        self.remember.setChecked(True)

        self.message = QLabel(tr(message) if message else "")
        self.message.setWordWrap(True)
        self.details = QLabel("")
        self.details.setWordWrap(True)

        self.check_button = QPushButton(tr("Проверить подключение"))
        self.check_button.clicked.connect(self.check)
        self.save_button = QPushButton(tr("Сохранить"))
        self.save_button.setDefault(True)
        self.save_button.clicked.connect(self.save)
        cancel_button = QPushButton(tr("Отмена"))
        cancel_button.clicked.connect(self.reject)

        form = QFormLayout()
        form.addRow(tr("Адрес сервера"), self.host)
        form.addRow(tr("Порт"), self.port)
        form.addRow(tr("Имя базы"), self.database)
        form.addRow(tr("Пользователь"), self.user)
        form.addRow(tr("Пароль"), self.password)
        form.addRow("", self.remember)

        actions = QHBoxLayout()
        actions.addWidget(self.check_button)
        actions.addStretch(1)
        actions.addWidget(self.save_button)
        actions.addWidget(cancel_button)

        layout = QVBoxLayout(self)
        layout.addWidget(self.message)
        layout.addLayout(form)
        layout.addWidget(self.details)
        layout.addLayout(actions)

    # ----- данные -----

    def values(self) -> dict:
        password = self.password.text()
        if not password and self.user.text().strip() == self._saved_user:
            password = self._saved_password   # пустое поле: пароль прежней учётной записи сохраняется
        return {
            "host": self.host.text().strip(),
            "port": int(self.port.value()),
            "database": self.database.text().strip(),
            "user": self.user.text().strip(),
            "password": password,
        }

    def _set_busy(self, busy: bool) -> None:
        self.check_button.setEnabled(not busy)
        self.save_button.setEnabled(not busy)

    # ----- действия -----

    def check(self) -> None:
        values = self.values()
        self._set_busy(True)
        self.details.setText(tr("Проверка…"))
        run_async(check_connection, self._checked, values["host"], values["port"], values["user"],
                  values["password"], values["database"])

    def _checked(self, result, error) -> None:
        self._set_busy(False)
        if error is not None:
            fail(self, str(error))
            return
        self._show(result)

    def _show(self, result) -> None:
        self.details.setText(tr(result.message) + ("\n" + "\n".join(result.lines) if result.lines else ""))
        self.details.setStyleSheet("" if result.ok else "color: #B3261E;")

    def save(self) -> None:
        values = self.values()
        self._set_busy(True)
        self.details.setText(tr("Проверка…"))
        run_async(check_connection, lambda result, error: self._saved(result, error, values),
                  values["host"], values["port"], values["user"], values["password"], values["database"])

    def _saved(self, result, error, values: dict) -> None:
        self._set_busy(False)
        if error is not None:
            fail(self, str(error))
            return
        self._show(result)
        if not result.ok:
            warn(self, tr("Настройки не сохранены: подключение не работает.") + "\n" + result.message,
                 tr("Подключение к базе данных"))
            return
        config.save_db_settings(host=values["host"], port=values["port"], database=values["database"],
                                user=values["user"], password=values["password"],
                                remember=self.remember.isChecked())
        reset_connection_pool()
        info(self, tr("Настройки подключения сохранены."), tr("Подключение к базе данных"))
        self.accept()


def ask_after_connection_error(message: str) -> str:
    """Окно при неудачном подключении в начале работы: RETRY, SETTINGS или EXIT."""
    box = QMessageBox(QMessageBox.Icon.Warning, tr("Нет соединения с базой данных"),
                      tr("Не удалось подключиться к базе данных MySQL.") + "\n\n" + message)
    retry = box.addButton(tr("Повторить"), QMessageBox.ButtonRole.AcceptRole)
    settings = box.addButton(tr("Настройки подключения…"), QMessageBox.ButtonRole.ActionRole)
    box.addButton(tr("Выйти"), QMessageBox.ButtonRole.RejectRole)
    box.exec()
    clicked = box.clickedButton()
    if clicked is retry:
        return RETRY
    if clicked is settings:
        return SETTINGS
    return EXIT
