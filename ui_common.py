"""Общая инфраструктура окон: фоновые задачи, режим сети, базовые классы, диалоги, схема маршрута."""
from __future__ import annotations

import functools
import inspect
import logging
import sys
import threading
from datetime import date, datetime
from typing import Any, Callable, Optional

from PySide6.QtCore import QEvent, QObject, QRect, Qt, QSettings, QTimer, Signal, QPropertyAnimation
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QComboBox,
    QDoubleSpinBox,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QInputDialog,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QSpinBox,
    QTableWidget,
    QTableWidgetItem,
    QSystemTrayIcon,
    QStyle,
    QWidget,
    QPushButton,
    QSpacerItem,
    QSizePolicy,
)

import api
from config import REFRESH_INTERVAL_MS
from connection import DatabaseError, tables_fingerprint
from localization import current_language, set_language, tr
from services import (
    ROLE_GUEST,
    FileAccessError,
    PermissionDenied,
    ServiceError,
    ValidationError,
    get_session,
)
from ui.toast_window_ui import Ui_ToastWindow

log = logging.getLogger("legends_parma")

STATE_NORMAL, STATE_LOADING, STATE_EMPTY, STATE_ERROR = 0, 1, 2, 3
TABLE_COLUMN_WIDTH = 130


class _Bridge(QObject):
    _finished = Signal(int)

    def __init__(self) -> None:
        super().__init__()
        self._jobs: dict[int, list] = {}
        self._lock = threading.Lock()
        self._next = 0
        self._finished.connect(self._deliver)

    def submit(self, func: Callable, callback: Callable, args: tuple, kwargs: dict) -> None:
        with self._lock:
            self._next += 1
            job_id = self._next
            self._jobs[job_id] = [callback, None, None]

        def target() -> None:
            try:
                result, error = func(*args, **kwargs), None
            except (ServiceError, DatabaseError) as exc:
                result, error = None, exc
            except Exception as exc:
                log.exception("Непредвиденная ошибка в фоновой задаче")
                result, error = None, exc
            with self._lock:
                self._jobs[job_id][1:] = [result, error]
            self._finished.emit(job_id)

        threading.Thread(target=target, daemon=True).start()

    def _deliver(self, job_id: int) -> None:
        with self._lock:
            callback, result, error = self._jobs.pop(job_id)
        try:
            callback(result, error)
        except RuntimeError as exc:
            if "Internal C++ object" not in str(exc):
                raise


_bridge: Optional[_Bridge] = None


def run_async(func: Callable, callback: Callable[[Any, Optional[Exception]], None], *args, **kwargs) -> None:
    """Выполняет func в фоновом потоке; callback(result, error) вызывается в потоке интерфейса."""
    global _bridge
    if _bridge is None:
        _bridge = _Bridge()
    _bridge.submit(func, callback, args, kwargs)


class Network(QObject):
    changed = Signal(bool)


_network: Optional[Network] = None


def network() -> Network:
    global _network
    if _network is None:
        _network = Network()
        api.add_status_listener(_network.changed.emit)
    return _network


def error_text(error: Exception) -> str:
    if isinstance(error, (ServiceError, DatabaseError)):
        return tr(str(error))
    log.error("Непредвиденная ошибка", exc_info=error)
    return tr("Непредвиденная ошибка. Подробности записаны в журнал приложения")


def info(parent: Optional[QWidget], text: str, title: str = "Готово") -> None:
    text, title = tr(text), tr(title)
    if parent is None:
        QMessageBox.information(parent, title, text)
        return
    log.info("Уведомление пользователю: %s", text)
    toast = QWidget(parent)
    ui = Ui_ToastWindow()
    ui.setupUi(toast)
    ui.toastLabel.setText(f"{title}: {text}")
    toast.adjustSize()
    toast.move(max(12, parent.width() - toast.width() - 18), 18)
    toast.raise_()
    toast.show()
    active = getattr(parent, "_lp_toasts", [])
    active.append(toast)
    parent._lp_toasts = active[-3:]
    QTimer.singleShot(5000, toast.deleteLater)
    if not parent.isActiveWindow():
        _show_desktop_notification(title, text)


def _show_desktop_notification(title: str, text: str) -> None:
    app = QApplication.instance()
    if app is None or not QSystemTrayIcon.isSystemTrayAvailable():
        return
    tray = getattr(app, "_lp_tray_icon", None)
    if tray is None:
        icon = app.windowIcon()
        if icon.isNull():
            icon = app.style().standardIcon(QStyle.StandardPixmap.SP_MessageBoxInformation)
        tray = QSystemTrayIcon(icon, app)
        tray.show()
        app._lp_tray_icon = tray
    tray.showMessage(title, text, QSystemTrayIcon.MessageIcon.Information, 5000)


def warn(parent: Optional[QWidget], text: str, title: str = "Проверьте данные") -> None:
    QMessageBox.warning(parent, tr(title), tr(text))


def fail(parent: Optional[QWidget], text: str, title: str = "Ошибка") -> None:
    QMessageBox.critical(parent, tr(title), tr(text))


def confirm(parent: Optional[QWidget], text: str, title: str = "Подтверждение",
            yes: str = "Да", no: str = "Нет") -> bool:
    box = QMessageBox(QMessageBox.Icon.Question, tr(title), tr(text), parent=parent)
    yes_button = box.addButton(tr(yes), QMessageBox.ButtonRole.AcceptRole)
    box.addButton(tr(no), QMessageBox.ButtonRole.RejectRole)
    box.setDefaultButton(box.buttons()[-1])
    box.exec()
    return box.clickedButton() is yes_button


def choose(parent: Optional[QWidget], title: str, label: str, items: list[str],
           current: int = 0) -> Optional[str]:
    dialog = QInputDialog(parent)
    dialog.setWindowTitle(tr(title))
    dialog.setLabelText(tr(label))
    translated_items = [tr(item) for item in items]
    dialog.setComboBoxItems(translated_items)
    dialog.setTextValue(translated_items[current] if translated_items else "")
    dialog.setOkButtonText(tr("Применить"))
    dialog.setCancelButtonText(tr("Отмена"))
    if dialog.exec() == QInputDialog.DialogCode.Accepted:
        value = dialog.textValue()
        return items[translated_items.index(value)] if value in translated_items else value
    return None


def _window_geometry_key(window: QWidget) -> str:
    return f"windows/{window.__class__.__name__}/geometry"


def save_window_geometry(window: QWidget, settings: Optional[QSettings] = None) -> None:
    (settings or QSettings()).setValue(_window_geometry_key(window), window.saveGeometry())


def restore_window_geometry(window: QWidget, settings: Optional[QSettings] = None) -> bool:
    geometry = (settings or QSettings()).value(_window_geometry_key(window))
    return bool(geometry) and window.restoreGeometry(geometry)


def persist_table_preferences(table: QTableWidget, settings: Optional[QSettings] = None) -> None:
    """Restores and persists a table's column order, widths, and active sort."""
    settings = settings or QSettings()
    header = table.horizontalHeader()
    window = table.window()
    table_name = table.objectName() or "table"
    key = f"tables/{window.__class__.__name__}/{table_name}/header"
    header.setSectionsMovable(True)
    state = settings.value(key)
    if state and not header.restoreState(state):
        log.warning("Не удалось восстановить настройки столбцов таблицы %s", table_name)

    def save_state(*_args: Any) -> None:
        settings.setValue(key, header.saveState())

    header.sectionResized.connect(save_state)
    header.sectionMoved.connect(save_state)
    header.sortIndicatorChanged.connect(save_state)


def setup_multi_sort(table: QTableWidget, sort_columns: Optional[list[int]] = None) -> None:
    """Настраивает мультисортировку таблицы.

    При клике на заголовок столбца таблица сортируется по нему,
    а предыдущие столбцы (sort_columns) используются как вторичный
    и третичный ключ сортировки.

    Если sort_columns не задан, используется один кликнутый столбец
    с сортировкой по содержимому ячеек (текст, число).
    """
    table.setSortingEnabled(True)
    header = table.horizontalHeader()
    header.setSortIndicatorShown(True)
    header.setSortIndicator(-1, Qt.SortOrder.AscendingOrder)

    if sort_columns:
        # Сохраняем список вторичных ключей
        table.setProperty("_multi_sort_columns", sort_columns)

        def _on_sort_changed(logical_index: int, order: Qt.SortOrder) -> None:
            # Снимаем обработчик чтобы не рекурсивно вызывать себя
            header.blockSignals(True)
            try:
                # Сортируем по первичному ключу (кликнутый столбец)
                table.sortItems(logical_index, order)
                # Затем стабилизируем по вторичным ключам
                secondary = table.property("_multi_sort_columns") or []
                if secondary:
                    # Python-сортировка строк по нескольким колонкам
                    rows = list(range(table.rowCount()))
                    cols_with_order = [(logical_index, order)] + [
                        (c, Qt.SortOrder.AscendingOrder) for c in secondary
                    ]

                    def _row_key(row: int) -> tuple:
                        key = []
                        for col, col_order in cols_with_order:
                            item = table.item(row, col)
                            text = item.text() if item else ""
                            # Пробуем как число
                            try:
                                val = float(text.replace(",", "."))
                                key.append((0, val if col_order == Qt.SortOrder.AscendingOrder else -val))
                            except (ValueError, AttributeError):
                                key.append((1, text.lower() if col_order == Qt.SortOrder.AscendingOrder else ""))
                        return tuple(key)

                    # Отключаем встроенную сортировку, применяем свою
                    table.setSortingEnabled(False)
                    rows.sort(key=_row_key)
                    # Переставляем строки
                    for new_pos, old_row in enumerate(rows):
                        if new_pos != old_row:
                            # Берём данные строки
                            row_items = []
                            for col in range(table.columnCount()):
                                item = table.takeItem(old_row, col)
                                row_items.append(item)
                            # Вставляем на новую позицию
                            table.insertRow(new_pos)
                            for col, item in enumerate(row_items):
                                if item is not None:
                                    table.setItem(new_pos, col, item)
                                else:
                                    table.setItem(new_pos, col, QTableWidgetItem())
                            # Удаляем дублирующую строку
                            table.removeRow(old_row + 1)
                    table.setSortingEnabled(True)
            finally:
                header.blockSignals(False)

        header.sortIndicatorChanged.connect(_on_sort_changed)


THEME_POLL_MS = 2000


def _windows_apps_use_dark() -> Optional[bool]:
    """Режим приложений из настроек Windows (реестр); None, если определить нельзя."""
    if sys.platform != "win32":
        return None
    try:
        import winreg

        path = r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize"
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, path) as key:
            value, _kind = winreg.QueryValueEx(key, "AppsUseLightTheme")
        return value == 0
    except OSError:
        return None


def current_theme() -> str:
    """Тема оформления по настройкам Windows: Qt сообщает схему, иначе читается реестр."""
    hints = QGuiApplication.styleHints()
    if hasattr(hints, "colorScheme"):
        scheme = hints.colorScheme()
        if scheme == Qt.ColorScheme.Dark:
            return "dark"
        if scheme == Qt.ColorScheme.Light:
            return "light"
    return "dark" if _windows_apps_use_dark() else "light"


class ThemeWatcher(QObject):
    changed = Signal()

    def __init__(self) -> None:
        super().__init__()
        self._theme = current_theme()
        hints = QGuiApplication.styleHints()
        if hasattr(hints, "colorSchemeChanged"):
            hints.colorSchemeChanged.connect(self._check)
        self._timer = QTimer(self)
        self._timer.setInterval(THEME_POLL_MS)
        self._timer.timeout.connect(self._check)
        self._timer.start()

    def _check(self, *_args: Any) -> None:
        theme = current_theme()
        if theme != self._theme:
            self._theme = theme
            self.changed.emit()


_theme_watcher: Optional[ThemeWatcher] = None


def theme_watcher() -> ThemeWatcher:
    global _theme_watcher
    if _theme_watcher is None:
        _theme_watcher = ThemeWatcher()
    return _theme_watcher


class ThemedWindow(QMainWindow):
    """Окно, переключающее тему оформления (светлая или тёмная) вслед за настройками Windows."""

    def init_theme(self) -> None:
        theme_watcher().changed.connect(self.on_theme_changed)
        self.on_theme_changed()

    def setWindowTitle(self, title: str) -> None:
        super().setWindowTitle(tr(title))

    def on_theme_changed(self) -> None:
        """Выставляет тему и перерисовывает все виджеты: у виджетов со своими стилями правила считаются сразу."""
        self.setProperty("theme", current_theme())
        for widget in [self] + self.findChildren(QWidget):
            widget.style().unpolish(widget)
            widget.style().polish(widget)

    def restore_saved_geometry(self) -> bool:
        return restore_window_geometry(self)

    def closeEvent(self, event) -> None:
        save_window_geometry(self)
        super().closeEvent(event)


def save_file(parent: QWidget, title: str, default_name: str, file_filter: str,
              writer: Callable[[str], None]) -> Optional[str]:
    """Диалог сохранения файла; при ошибке записи предлагает выбрать другое место."""
    while True:
        path, _ = QFileDialog.getSaveFileName(parent, tr(title), default_name, tr(file_filter))
        if not path:
            return None
        try:
            writer(path)
            return path
        except FileAccessError as exc:
            if not confirm(parent, f"{exc}.\nВыбрать другое место для сохранения?",
                           "Не удалось сохранить файл", yes="Выбрать", no="Отмена"):
                return None


def set_flag(widget: QWidget, name: str, value: bool) -> None:
    """Выставляет свойство для QSS-правил вида [name="true"] и перерисовывает виджет."""
    widget.setProperty(name, "true" if value else "false")
    widget.style().unpolish(widget)
    widget.style().polish(widget)


_ERROR_BORDER = "border: 2px solid #e74c3c;"
_NORMAL_BORDER = ""


def mark_invalid(widget: QWidget, invalid: bool, message: str = "") -> None:
    set_flag(widget, "error", invalid)
    widget.setToolTip(tr(message) if invalid else "")
    # Мгновенная визуальная подсветка поля
    if isinstance(widget, (QLineEdit, QComboBox, QSpinBox, QDoubleSpinBox)):
        widget.setStyleSheet(_ERROR_BORDER if invalid else _NORMAL_BORDER)


def show_validation(parent: QWidget, errors: dict[str, str], fields: dict[str, QWidget]) -> None:
    for key, widget in fields.items():
        mark_invalid(widget, key in errors, errors.get(key, ""))
    warn(parent, "\n".join(f"• {tr(m)}" for m in errors.values()))


def guarded(func: Callable) -> Callable:
    """Обработчик действия пользователя: ошибки логики и БД показываются сообщением."""
    count = len(inspect.signature(func).parameters) - 1

    @functools.wraps(func)
    def wrapper(self, *args):
        try:
            return func(self, *args[:count])
        except ValidationError as exc:
            warn(self, "\n".join(f"• {tr(m)}" for m in exc.errors.values()))
        except PermissionDenied as exc:
            warn(self, str(exc), "Недостаточно прав")
        except ServiceError as exc:
            warn(self, str(exc), "Действие не выполнено")
        except DatabaseError as exc:
            fail(self, str(exc))

    return wrapper


def fmt_num(value: Any, digits: int = 1) -> str:
    if value is None:
        return "—"
    formatted = f"{float(value):.{digits}f}"
    return formatted if current_language() == "en" else formatted.replace(".", ",")


def fmt_date(value: Optional[date]) -> str:
    if value is None:
        return "—"
    return value.strftime("%m/%d/%Y" if current_language() == "en" else "%d.%m.%Y")


def fmt_datetime(value: Optional[datetime]) -> str:
    if value is None:
        return "—"
    date_format = "%m/%d/%Y %H:%M" if current_language() == "en" else "%d.%m.%Y %H:%M"
    return value.strftime(date_format)


def stars(rating: float) -> str:
    full = max(0, min(5, int(round(rating))))
    return "★" * full + "☆" * (5 - full)


class SortItem(QTableWidgetItem):
    """Ячейка таблицы с собственным ключом сортировки (числа сортируются как числа)."""

    def __init__(self, text: str, key: Any = None):
        super().__init__(text)
        self._key = key if key is not None else text.casefold()

    def __lt__(self, other: QTableWidgetItem) -> bool:
        if isinstance(other, SortItem):
            return self._key < other._key
        return super().__lt__(other)


def table_item(text: str, key: Any = None, row_id: Any = None,
               align: Optional[Qt.AlignmentFlag] = None) -> SortItem:
    item = SortItem(text, key)
    item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsEditable)
    if row_id is not None:
        item.setData(Qt.ItemDataRole.UserRole, row_id)
    if align is not None:
        item.setTextAlignment(align | Qt.AlignmentFlag.AlignVCenter)
    return item


def setup_table(table: QTableWidget, sortable: bool = False, stretch: int = 0) -> None:
    """Таблица только для чтения; колонка stretch занимает свободное место, остальные по содержимому."""
    table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
    table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
    table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
    table.verticalHeader().hide()
    header = table.horizontalHeader()
    header.setStretchLastSection(False)
    header.setDefaultSectionSize(TABLE_COLUMN_WIDTH)
    for column in range(table.columnCount()):
        mode = QHeaderView.ResizeMode.Stretch if column == stretch else QHeaderView.ResizeMode.Interactive
        header.setSectionResizeMode(column, mode)
    header.setMinimumSectionSize(70)
    table.setSortingEnabled(sortable)
    persist_table_preferences(table)


def selected_id(table: QTableWidget) -> Optional[int]:
    row = table.currentRow()
    if row < 0 or table.item(row, 0) is None:
        return None
    return table.item(row, 0).data(Qt.ItemDataRole.UserRole)


def fill_table(table: QTableWidget, rows: list[list[SortItem]]) -> None:
    """Заполняет таблицу, сохраняя сортировку и выбранную строку (по идентификатору в первой колонке)."""
    keep_id = selected_id(table)
    sortable = table.isSortingEnabled()
    column = table.horizontalHeader().sortIndicatorSection()
    order = table.horizontalHeader().sortIndicatorOrder()
    table.blockSignals(True)
    table.setSortingEnabled(False)
    table.clearSelection()
    table.setRowCount(len(rows))
    for r, items in enumerate(rows):
        for c, item in enumerate(items):
            table.setItem(r, c, item)
    if sortable:
        table.setSortingEnabled(True)
        if column >= 0:
            table.sortByColumn(column, order)
    table.blockSignals(False)
    if keep_id is not None:
        for r in range(table.rowCount()):
            item = table.item(r, 0)
            if item is not None and item.data(Qt.ItemDataRole.UserRole) == keep_id:
                table.selectRow(r)
                break
    table.itemSelectionChanged.emit()


def set_banner(ui: Any, kind: str, text: Optional[str]) -> None:
    """Показывает или скрывает баннер результата (success/error) вместе с его текстом."""
    label = getattr(ui, f"lbl_{kind}", None)
    frame = getattr(ui, f"{kind}Banner", None)
    visible = text is not None
    if label is not None:
        if visible:
            label.setText(tr(text))
        label.setVisible(visible)
    if frame is not None:
        frame.setVisible(visible)


class LanguageSegment:
    """Компактный переключатель RU/EN с движущимся активным сегментом."""

    def __init__(self, frame: QWidget, on_change: Callable[[str], None]) -> None:
        self.frame = frame
        self.on_change = on_change
        old_layout = frame.layout()
        if old_layout is not None:
            while old_layout.count():
                item = old_layout.takeAt(0)
                widget = item.widget()
                if widget is not None:
                    widget.deleteLater()
            frame.setLayout(QHBoxLayout())
        frame.setObjectName("languageSwitch")
        frame.setFixedSize(88, 28)
        frame.setStyleSheet(
            "QFrame#languageSwitch { background: #EDE6D9; border: 1px solid #D4CBBE; border-radius: 14px; } "
            "QMainWindow[theme=\"dark\"] QFrame#languageSwitch { background: #34312C; border: 1px solid #4A453E; }"
        )
        layout = frame.layout()
        layout.setContentsMargins(2, 2, 2, 2)
        layout.setSpacing(0)
        self.indicator = QFrame(frame)
        self.indicator.setFixedSize(42, 22)
        self.indicator.move(2, 2)
        self.indicator.setStyleSheet(
            "QFrame { background: #4A6741; border-radius: 11px; }"
        )
        self.ru = QPushButton("RU", frame)
        self.en = QPushButton("EN", frame)
        for button in (self.ru, self.en):
            button.setCheckable(True)
            button.setFixedSize(42, 22)
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            button.setText("RU" if button is self.ru else "EN")
            button.setStyleSheet(
                "QPushButton { border: none; background: transparent; color: #6B6560; "
                "font-size: 9pt; font-weight: 600; border-radius: 11px; } "
                "QPushButton:hover { color: #2C2A26; } "
                "QMainWindow[theme=\"dark\"] QPushButton { color: #A8A096; } "
                "QMainWindow[theme=\"dark\"] QPushButton:hover { color: #ECE7DE; }"
            )
        layout.addWidget(self.ru)
        layout.addWidget(self.en)
        self.ru.raise_()
        self.en.raise_()
        self.ru.clicked.connect(lambda: self.select("ru", True))
        self.en.clicked.connect(lambda: self.select("en", True))
        self.animation = QPropertyAnimation(self.indicator, b"geometry", frame)
        self.animation.setDuration(180)

    def select(self, language: str, notify: bool = False) -> None:
        ru_selected = language == "ru"
        self.ru.setChecked(ru_selected)
        self.en.setChecked(not ru_selected)
        dark = current_theme() == "dark"
        selected_color = "#55794A" if dark else "#4A6741"
        self.indicator.setStyleSheet(
            f"QFrame {{ background: {selected_color}; border-radius: 11px; }}"
        )
        for button, selected in ((self.ru, ru_selected), (self.en, not ru_selected)):
            button.setText("RU" if button is self.ru else "EN")
            text_color = "#FFFFFF" if selected else ("#A8A096" if dark else "#6B6560")
            button.setStyleSheet(
                "QPushButton { border: none; background: transparent; "
                f"color: {text_color}; font-size: 9pt; font-weight: 600; border-radius: 11px; }}"
            )
        target = QRect(2, 2, 42, 22) if ru_selected else QRect(44, 2, 42, 22)
        self.animation.stop()
        self.animation.setStartValue(self.indicator.geometry())
        self.animation.setEndValue(target)
        self.animation.start()
        if notify:
            self.on_change(language)


def setup_segmented_language_switch(frame: QWidget, on_change: Callable[[str], None]) -> LanguageSegment:
    segment = LanguageSegment(frame, on_change)
    frame._language_segment = segment
    return segment


class BaseWindow(ThemedWindow):
    TAB_INDEX: Optional[int] = None
    WATCH_TABLES: Optional[tuple] = None
    closed = Signal()

    _alive: set = set()
    tab_windows: dict[int, type] = {}
    logout_handler: Optional[Callable[[], None]] = None

    def __init__(self, ui_class: type, nested: bool = False):
        super().__init__()
        if nested:
            self.TAB_INDEX = None
        self.ui = ui_class()
        self.ui.setupUi(self)
        self.restore_saved_geometry()
        self.init_theme()
        self.setWindowTitle(tr("Легенды Пармы"))
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose, True)
        self._silent = False
        self._child: Optional[BaseWindow] = None
        BaseWindow._alive.add(self)
        self.destroyed.connect(functools.partial(BaseWindow._alive.discard, self))
        self._setup_header()
        self._setup_tabs()
        self._fingerprint: Optional[str] = None
        self._watch_busy = False
        if self.WATCH_TABLES is not None:
            self._watch_timer = QTimer(self)
            self._watch_timer.setInterval(REFRESH_INTERVAL_MS)
            self._watch_timer.timeout.connect(self._poll)
            self._watch_timer.start()
            QTimer.singleShot(0, self._poll)

    def watch_fingerprint(self) -> str:
        return tables_fingerprint(*self.WATCH_TABLES)

    def _poll(self) -> None:
        if self._watch_busy or not self.isVisible():
            return
        self._watch_busy = True
        run_async(self.watch_fingerprint, self._polled)

    def _polled(self, value: Optional[str], error: Optional[Exception]) -> None:
        self._watch_busy = False
        if error is not None or value is None:
            return
        if self._fingerprint is None:
            self._fingerprint = value
        elif value != self._fingerprint:
            self._fingerprint = value
            self.refresh()

    def _setup_header(self) -> None:
        session = get_session()
        self._role = session.role if session else ROLE_GUEST
        language_combo = getattr(self.ui, "languageCombo", None)
        language_ru = getattr(self.ui, "languageRu", None)
        language_en = getattr(self.ui, "languageEn", None)
        if language_ru is not None and language_en is not None:
            language_switch = getattr(self.ui, "languageSwitch", None)
            if language_switch is not None:
                segment = setup_segmented_language_switch(
                    language_switch, lambda language: self.change_language(language)
                )
                segment.select(current_language(), False)
                self.ui.languageRu = segment.ru
                self.ui.languageEn = segment.en
        if language_combo is not None:
            language_combo.addItem(tr("Русский"), "ru")
            language_combo.addItem(tr("English"), "en")
            language_combo.setCurrentIndex(language_combo.findData(current_language()))
            language_combo.currentIndexChanged.connect(self.change_language)
        self.ui.logout_btn.clicked.connect(self.on_logout)
        network().changed.connect(self.apply_network)
        self.apply_network(api.is_online())

    def change_language(self, index: Any) -> None:
        language_combo = getattr(self.ui, "languageCombo", None)
        if isinstance(index, str):
            language = index
        else:
            language = language_combo.itemData(index) if language_combo is not None else None
        if language and language != current_language():
            self._changing_language = True
            try:
                set_language(QApplication.instance(), language)
            finally:
                self._changing_language = False
            self._apply_current_language()

    def _refresh_header_language(self) -> None:
        language_combo = getattr(self.ui, "languageCombo", None)
        language_ru = getattr(self.ui, "languageRu", None)
        language_en = getattr(self.ui, "languageEn", None)
        if language_ru is not None and language_en is not None:
            segment = getattr(getattr(self.ui, "languageSwitch", None), "_language_segment", None)
            if segment is not None:
                segment.select(current_language(), False)
        if language_combo is not None:
            language_combo.setItemText(0, tr("Русский"))
            language_combo.setItemText(1, tr("English"))
            language_combo.setCurrentIndex(language_combo.findData(current_language()))
        session = get_session()
        self.ui.logout_btn.setText(tr("Войти" if session is None or session.is_guest else "Выйти"))
        self._refresh_network_widgets(api.is_online())

    def changeEvent(self, event) -> None:
        super().changeEvent(event)
        if event.type() != QEvent.Type.LanguageChange or not hasattr(self, "ui"):
            return
        if getattr(self, "_changing_language", False):
            return
        self._apply_current_language()

    def _apply_current_language(self) -> None:
        tabs = getattr(self.ui, "tabWidget", None)
        signals_were_blocked = tabs.blockSignals(True) if tabs is not None else False
        self.ui.retranslateUi(self)
        if tabs is not None:
            tabs.blockSignals(signals_were_blocked)
        self.setWindowTitle(tr("Легенды Пармы"))
        self._refresh_header_language()
        if self.isVisible():
            self.refresh()

    def apply_network(self, online: bool) -> None:
        self._refresh_network_widgets(online)

    def _refresh_network_widgets(self, online: bool) -> None:
        set_flag(self.ui.status_lb, "online", online)
        mode = "Онлайн" if online else "Офлайн"
        self.ui.role_lb.setText(f"{tr(mode)} · {tr(self._role)}")
        banner = getattr(self.ui, "offlineBanner", None)
        if banner is not None:
            banner.setVisible(not online)
            self.ui.lbl_offline.setText(tr("Офлайн — внешние сервисы недоступны, данные из локальной базы"))

    def _setup_tabs(self) -> None:
        tabs = self.ui.tabWidget
        if self.TAB_INDEX is None:
            tabs.hide()
            return
        session = get_session()
        if session is None or session.is_guest:
            visible = {0}
        elif session.is_admin:
            visible = set(range(tabs.count()))
        else:
            visible = {0, 1, 2, 3}
        for index in range(tabs.count()):
            tabs.setTabVisible(index, index in visible)
        tabs.setCurrentIndex(self.TAB_INDEX)
        tabs.currentChanged.connect(self._on_tab_changed)

    def _on_tab_changed(self, index: int) -> None:
        if index == self.TAB_INDEX:
            return
        target = BaseWindow.tab_windows.get(index)
        if target is None:
            return
        try:
            self.navigate(target)
        except (ServiceError, DatabaseError) as exc:
            fail(self, str(exc))

    def navigate(self, window_class: type, *args: Any, **kwargs: Any) -> None:
        """Заменяет текущее окно другим окном раздела."""
        try:
            window = window_class(*args, **kwargs)
        except Exception:
            if self.TAB_INDEX is not None:
                self.ui.tabWidget.blockSignals(True)
                self.ui.tabWidget.setCurrentIndex(self.TAB_INDEX)
                self.ui.tabWidget.blockSignals(False)
            raise
        window.setGeometry(self.geometry())
        window.showMaximized() if self.isMaximized() else window.show()
        self.close_silently()

    def close_silently(self) -> None:
        self._silent = True
        self.close()

    def open_child(self, child: "BaseWindow") -> None:
        """Открывает вложенное окно на месте текущего; возврат выполняется закрытием вложенного."""
        self._child = child
        child.closed.connect(self._on_child_closed)
        child.setGeometry(self.geometry())
        child.showMaximized() if self.isMaximized() else child.show()
        self.hide()

    def _on_child_closed(self) -> None:
        child, self._child = self._child, None
        if child is not None:
            self.setGeometry(child.geometry())
            if child.isMaximized():
                self.showMaximized()
            else:
                self.show()
        self.refresh()

    def refresh(self) -> None:
        pass

    def on_logout(self) -> None:
        if BaseWindow.logout_handler:
            BaseWindow.logout_handler()

    def closeEvent(self, event) -> None:
        if not self._silent:
            self.closed.emit()
        super().closeEvent(event)


class ListWindow(BaseWindow):
    """Окно со стеком состояний: данные, загрузка, пусто, ошибка."""

    def __init__(self, ui_class: type):
        super().__init__(ui_class)
        self.setMinimumSize(1024, 768)
        self._load_token = 0
        self._silent_reload = False
        self.ui.btnRetry.clicked.connect(self.reload)

    def set_state(self, state: int) -> None:
        self.ui.stateStack.setCurrentIndex(state)

    def load(self, func: Callable, on_ok: Callable[[Any], None], *args: Any) -> None:
        """Загружает данные в фоне. Фоновое обновление не показывает экран загрузки."""
        self._load_token += 1
        token = self._load_token
        if not self._silent_reload:
            self.set_state(STATE_LOADING)
        self._silent_reload = False
        run_async(func, lambda result, error: self._loaded(token, on_ok, result, error), *args)

    def _loaded(self, token: int, on_ok: Callable, result: Any, error: Optional[Exception]) -> None:
        if token != self._load_token:
            return
        if error is not None:
            self.ui.lblErrorMessage.setText(error_text(error))
            self.set_state(STATE_ERROR)
            return
        on_ok(result)

    def reload(self) -> None:
        raise NotImplementedError

    def refresh(self) -> None:
        self._silent_reload = True
        self.reload()


class SearchDelay:
    """Запускает reload через 300 мс после последнего ввода в поле поиска."""

    def __init__(self, window: ListWindow, line_edit: QWidget):
        self._timer = QTimer(window)
        self._timer.setSingleShot(True)
        self._timer.setInterval(300)
        self._timer.timeout.connect(window.reload)
        line_edit.textChanged.connect(lambda _text: self._timer.start())
