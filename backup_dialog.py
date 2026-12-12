"""Окно настроек бэкапов (открывается кнопкой «Создать бэкап» в настройках администратора)."""
from __future__ import annotations

from typing import Optional

from PySide6.QtCore import QTime
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QDialog, QFileDialog, QFormLayout, QHBoxLayout, QLabel, QLineEdit,
    QListWidget, QPushButton, QSpinBox, QTimeEdit, QVBoxLayout, QWidget,
)

import backup_scheduler
import backups
import notifier
import secrets_store
from localization import tr, tr_fmt
from ui_common import guarded, info, run_async, warn


class BackupSettingsDialog(QDialog):
    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setWindowTitle(tr("Настройки бэкапа"))
        self.setMinimumWidth(680)
        self._busy = False
        s = backups.load_settings()

        self.root_edit = QLineEdit(s.root)
        self.root_edit.setPlaceholderText(str(backups.default_root()))
        self.copy_edit = QLineEdit(s.copy_dir)
        self.copy_edit.setPlaceholderText(tr("Пусто — только локально"))
        self.project_edit = QLineEdit(s.project_dir)
        self.include_files = QCheckBox(tr("Включать файлы проекта в еженедельные и ежемесячные копии"))
        self.include_files.setChecked(s.include_files)

        self.keep_daily = self._spin(1, 365, s.keep_daily)
        self.keep_weekly = self._spin(1, 104, s.keep_weekly)
        self.keep_monthly = self._spin(1, 120, s.keep_monthly)

        self.time_edit = QTimeEdit()
        self.time_edit.setDisplayFormat("HH:mm")
        hour, minute = backups._parse_time(s.daily_time) or (22, 0)
        self.time_edit.setTime(QTime(hour, minute))

        self.weekly_day = QComboBox()
        self.weekly_day.addItems([tr(name) for name in backups.WEEKDAY_NAMES])
        self.weekly_day.setCurrentIndex(s.weekly_day)
        self.monthly_day = self._spin(1, 28, s.monthly_day)

        self.encrypt = QCheckBox(tr("Шифровать архивы паролем (AES-256)"))
        self.encrypt.setChecked(s.encrypt)
        self.password = QLineEdit()
        self.password.setEchoMode(QLineEdit.EchoMode.Password)
        self.password_state = QLabel()

        self.verify_after = QCheckBox(tr("Проверять восстановление после каждого бэкапа"))
        self.verify_after.setChecked(s.verify_after)
        self.verify_hint = QLabel(tr(
            "Нужны LP_BACKUP_VERIFY_USER и LP_BACKUP_VERIFY_PASSWORD в .env (учётная запись проверки, см. руководство)."))
        self.verify_hint.setWordWrap(True)
        self.schedule_enabled = QCheckBox(tr("Запускать по расписанию (работает, пока открыта программа или запущен режим --scheduler)"))
        self.schedule_enabled.setChecked(s.schedule_enabled)
        self.schedule_info = QLabel()
        self.schedule_info.setWordWrap(True)
        self.chat_edit = QLineEdit(s.telegram_chat_id)
        self.chat_edit.setPlaceholderText(tr("Например -1001234567890 или @имя_канала; пусто — без уведомлений"))
        self.test_notify_button = QPushButton(tr("Проверить уведомление"))
        self.test_notify_button.clicked.connect(self.test_notification)
        self.bot_state = QLabel()
        self.bot_state.setWordWrap(True)

        form = QFormLayout()
        form.addRow(tr("Папка бэкапов"), self._row(self.root_edit, self._browse(self.root_edit)))
        form.addRow(tr("Дополнительная копия"), self._row(self.copy_edit, self._browse(self.copy_edit)))
        form.addRow(tr("Папка файлов проекта"), self._row(self.project_edit, self._browse(self.project_edit)))
        form.addRow("", self.include_files)
        form.addRow(tr("Хранить ежедневных копий"), self.keep_daily)
        form.addRow(tr("Хранить еженедельных копий"), self.keep_weekly)
        form.addRow(tr("Хранить ежемесячных копий"), self.keep_monthly)
        form.addRow(tr("Время ежедневного бэкапа"), self.time_edit)
        form.addRow(tr("День еженедельного бэкапа"), self.weekly_day)
        form.addRow(tr("День ежемесячного бэкапа (1–28)"), self.monthly_day)
        form.addRow("", self.encrypt)
        form.addRow(tr("Пароль шифрования"), self.password)
        form.addRow("", self.password_state)
        form.addRow("", self.verify_after)
        form.addRow("", self.verify_hint)
        form.addRow("", self.schedule_enabled)
        form.addRow("", self.schedule_info)
        form.addRow(tr("Telegram: chat ID для уведомлений"), self._row(self.chat_edit, self.test_notify_button))
        form.addRow("", self.bot_state)

        self.kind = QComboBox()
        for kind in backups.KINDS:
            self.kind.addItem(tr(backups.KIND_LABELS[kind]), kind)
        self.run_button = QPushButton(tr("Создать бэкап сейчас"))
        self.run_button.clicked.connect(self.run_now)
        self.save_button = QPushButton(tr("Сохранить и применить"))
        self.save_button.clicked.connect(self.save)
        close_button = QPushButton(tr("Закрыть"))
        close_button.clicked.connect(self.reject)

        actions = QHBoxLayout()
        actions.addWidget(self.kind)
        actions.addWidget(self.run_button)
        actions.addStretch(1)
        actions.addWidget(self.save_button)
        actions.addWidget(close_button)

        self.backup_list = QListWidget()
        self.backup_list.setMinimumHeight(140)

        layout = QVBoxLayout(self)
        layout.addLayout(form)
        layout.addLayout(actions)
        layout.addWidget(QLabel(tr("Архивы в папке бэкапов (новые сверху):")))
        layout.addWidget(self.backup_list)

        self.encrypt.toggled.connect(self._refresh_password_state)
        self.schedule_enabled.toggled.connect(self._refresh_schedule_info)
        self._refresh_password_state()
        self._refresh_schedule_info()
        self._refresh_bot_state()
        self.refresh_list()

    def _refresh_bot_state(self) -> None:
        if secrets_store.has_secret(secrets_store.BOT_TOKEN):
            self.bot_state.setText(tr("Токен бота сохранён. Уведомления уйдут в чат, указанный выше."))
        else:
            self.bot_state.setText(tr("Токен бота не сохранён: задайте его в настройках программы (раздел «Токен бота»)."))
    def _refresh_schedule_info(self) -> None:
        if not self.schedule_enabled.isChecked():
            self.schedule_info.setText(tr("Расписание выключено."))
            return
        s = self.collect()
        if backups.validate_settings(s):
            self.schedule_info.setText(tr("Исправьте ошибки в настройках, чтобы увидеть время запусков."))
            return
        lines = backup_scheduler.next_runs_text(s)
        self.schedule_info.setText(tr("Следующие запуски: ") + "; ".join(lines) if lines else "")

    # ----- элементы -----

    @staticmethod
    def _spin(low: int, high: int, value: int) -> QSpinBox:
        spin = QSpinBox()
        spin.setRange(low, high)
        spin.setValue(value)
        return spin

    @staticmethod
    def _row(edit: QWidget, button: QWidget) -> QWidget:
        row = QWidget()
        layout = QHBoxLayout(row)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(edit, 1)
        layout.addWidget(button)
        return row

    def _browse(self, edit: QLineEdit) -> QPushButton:
        button = QPushButton(tr("Обзор…"))

        def pick() -> None:
            folder = QFileDialog.getExistingDirectory(self, tr("Выберите папку"), edit.text() or "")
            if folder:
                edit.setText(folder)
        button.clicked.connect(pick)
        return button

    def _refresh_password_state(self) -> None:
        if not self.encrypt.isChecked():
            self.password_state.setText(tr("Архивы сохраняются без шифрования."))
        elif backups.has_encryption_password():
            self.password_state.setText(tr("Пароль задан. Введите новый, чтобы заменить; пустое поле оставляет текущий."))
        else:
            self.password_state.setText(tr("Пароль не задан: введите его, иначе сохранение не выполнится."))

    # ----- данные -----

    def collect(self) -> backups.BackupSettings:
        time = self.time_edit.time()
        return backups.BackupSettings(
            root=self.root_edit.text().strip(),
            copy_dir=self.copy_edit.text().strip(),
            project_dir=self.project_edit.text().strip(),
            include_files=self.include_files.isChecked(),
            keep_daily=self.keep_daily.value(),
            keep_weekly=self.keep_weekly.value(),
            keep_monthly=self.keep_monthly.value(),
            daily_time=f"{time.hour():02d}:{time.minute():02d}",
            weekly_day=self.weekly_day.currentIndex(),
            monthly_day=self.monthly_day.value(),
            encrypt=self.encrypt.isChecked(),
            verify_after=self.verify_after.isChecked(),
            schedule_enabled=self.schedule_enabled.isChecked(),
            telegram_chat_id=self.chat_edit.text().strip(),
        )

    def _password_for_run(self) -> str:
        return self.password.text() or backups.encryption_password()

    def refresh_list(self) -> None:
        self.backup_list.clear()
        try:
            items = backups.list_backups(backups.load_settings())
        except OSError as exc:
            self.backup_list.addItem(tr("Не удалось прочитать папку: {error}").format(error=exc))
            return
        if not items:
            self.backup_list.addItem(tr("Архивов пока нет"))
            return
        for item in items:
            size_mb = item.size / 1048576
            self.backup_list.addItem(
                f"{item.created:%d.%m.%Y %H:%M}  {tr(backups.KIND_LABELS[item.kind])}  "
                + tr_fmt("{size:.1f} МБ  {path}", size=size_mb, path=item.path))

    # ----- действия -----

    @guarded
    def save(self) -> None:
        s = self.collect()
        errors = backups.validate_settings(s)
        if errors:
            warn(self, "\n".join(f"• {tr(message)}" for message in errors.values()))
            return
        if s.encrypt and not self.password.text() and not backups.has_encryption_password():
            warn(self, tr("Для шифрования задайте пароль."))
            return
        was_enabled = backups.load_settings().schedule_enabled
        try:
            backups.save_settings(s)
            if self.password.text():
                backups.set_encryption_password(self.password.text())
            self.password.clear()
        except backups.BackupError as exc:
            warn(self, str(exc))
            return
        backup_scheduler.on_settings_saved(was_enabled, s)
        if s.schedule_enabled:
            backup_scheduler.start_background()
        lines = backup_scheduler.next_runs_text(s) if s.schedule_enabled else [tr("Расписание выключено.")]
        self._refresh_schedule_info()
        info(self, tr("Настройки сохранены.") + "\n" + "\n".join(lines), tr("Настройки бэкапа"))
        self.refresh_list()

    def _notify_run(self, result, error) -> None:
        pending = getattr(self, "_pending", None)
        if not pending or not pending[1].telegram_chat_id.strip():
            return
        kind, s = pending
        label = tr(backups.KIND_LABELS[kind])
        if error is not None:
            ok, message = False, str(error)
        else:
            ok = result.verify_ok is not False
            message = tr("Создан {name}").format(name=result.path.name)
            if result.verify_ok is False:
                message += "; " + tr("Проверка восстановления не пройдена: {message}").format(message=result.verify_message)
        run_async(notifier.notify_backup_result, lambda _r, _e: None, s.telegram_chat_id, label, ok, message)

    @guarded
    def test_notification(self) -> None:
        chat = self.chat_edit.text().strip()
        if not notifier.configured(chat):
            warn(self, tr("Укажите chat ID и сохраните токен бота в настройках программы."), tr("Уведомления"))
            return
        if notifier.chat_id_error(chat):
            warn(self, notifier.chat_id_error(chat), tr("Уведомления"))
            return
        self.test_notify_button.setEnabled(False)

        def done(_result, error) -> None:
            self.test_notify_button.setEnabled(True)
            if error is not None:
                warn(self, tr(str(error)), tr("Уведомления"))
            else:
                info(self, tr("Тестовое сообщение отправлено в Telegram."), tr("Уведомления"))

        run_async(notifier.send_test, done, chat)

    @guarded
    def run_now(self) -> None:
        if self._busy:
            return
        s = self.collect()
        errors = backups.validate_settings(s)
        if errors:
            warn(self, "\n".join(f"• {tr(message)}" for message in errors.values()))
            return
        if s.encrypt and not self._password_for_run():
            warn(self, tr("Для шифрования задайте пароль."))
            return
        kind = self.kind.currentData()
        self._pending = (kind, s)
        self._busy = True
        self.run_button.setEnabled(False)
        self.run_button.setText(tr("Выполняется…"))
        run_async(backups.make_backup, lambda result, error: self._run_done(result, error),
                  kind, s, self._password_for_run())

    def _run_done(self, result, error) -> None:
        self._busy = False
        self.run_button.setEnabled(True)
        self.run_button.setText(tr("Создать бэкап сейчас"))
        self._notify_run(result, error)
        if error is not None:
            warn(self, tr("Бэкап не создан: {error}").format(error=error), tr("Бэкап"))
            return
        text = tr("Бэкап создан: {name}").format(name=result.path.name) + \
            f"\n{tr('Размер')}: {result.size / 1048576:.1f} МБ"
        if result.verify_ok is True:
            text += "\n" + tr("Восстановление проверено.")
        elif result.verify_ok is False:
            text += "\n" + tr("Проверка восстановления не пройдена: {message}").format(message=result.verify_message)
        if result.warnings:
            text += "\n" + "\n".join(f"• {w}" for w in result.warnings)
            warn(self, text, tr("Бэкап"))
        else:
            info(self, text, tr("Бэкап"))
        self.refresh_list()
