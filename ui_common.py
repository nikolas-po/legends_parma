"""Общая инфраструктура окон: фоновые задачи, режим сети, базовые классы, диалоги, схема маршрута."""
from __future__ import annotations

import functools
import inspect
import logging
import sys
import threading
from datetime import date, datetime
from typing import Any, Callable, Optional

from PySide6.QtCore import QObject, Qt, QTimer, Signal
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import (
    QAbstractItemView,
    QFileDialog,
    QHeaderView,
    QInputDialog,
    QMainWindow,
    QMessageBox,
    QTableWidget,
    QTableWidgetItem,
    QWidget,
)

import api
from config import REFRESH_INTERVAL_MS
from connection import DatabaseError, tables_fingerprint
from services import (
    ROLE_GUEST,
    FileAccessError,
    PermissionDenied,
    ServiceError,
    ValidationError,
    get_session,
)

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
        return str(error)
    log.error("Непредвиденная ошибка", exc_info=error)
    return "Непредвиденная ошибка. Подробности записаны в журнал приложения"


def info(parent: Optional[QWidget], text: str, title: str = "Готово") -> None:
    QMessageBox.information(parent, title, text)


def warn(parent: Optional[QWidget], text: str, title: str = "Проверьте данные") -> None:
    QMessageBox.warning(parent, title, text)


def fail(parent: Optional[QWidget], text: str, title: str = "Ошибка") -> None:
    QMessageBox.critical(parent, title, text)


def confirm(parent: Optional[QWidget], text: str, title: str = "Подтверждение",
            yes: str = "Да", no: str = "Нет") -> bool:
    box = QMessageBox(QMessageBox.Icon.Question, title, text, parent=parent)
    yes_button = box.addButton(yes, QMessageBox.ButtonRole.AcceptRole)
    box.addButton(no, QMessageBox.ButtonRole.RejectRole)
    box.setDefaultButton(box.buttons()[-1])
    box.exec()
    return box.clickedButton() is yes_button


def choose(parent: Optional[QWidget], title: str, label: str, items: list[str],
           current: int = 0) -> Optional[str]:
    dialog = QInputDialog(parent)
    dialog.setWindowTitle(title)
    dialog.setLabelText(label)
    dialog.setComboBoxItems(items)
    dialog.setTextValue(items[current] if items else "")
    dialog.setOkButtonText("Применить")
    dialog.setCancelButtonText("Отмена")
    if dialog.exec() == QInputDialog.DialogCode.Accepted:
        return dialog.textValue()
    return None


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

    def on_theme_changed(self) -> None:
        """Выставляет тему и перерисовывает все виджеты: у виджетов со своими стилями правила считаются сразу."""
        self.setProperty("theme", current_theme())
        for widget in [self] + self.findChildren(QWidget):
            widget.style().unpolish(widget)
            widget.style().polish(widget)


def save_file(parent: QWidget, title: str, default_name: str, file_filter: str,
              writer: Callable[[str], None]) -> Optional[str]:
    """Диалог сохранения файла; при ошибке записи предлагает выбрать другое место."""
    while True:
        path, _ = QFileDialog.getSaveFileName(parent, title, default_name, file_filter)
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


def mark_invalid(widget: QWidget, invalid: bool, message: str = "") -> None:
    set_flag(widget, "error", invalid)
    widget.setToolTip(message if invalid else "")


def show_validation(parent: QWidget, errors: dict[str, str], fields: dict[str, QWidget]) -> None:
    for key, widget in fields.items():
        mark_invalid(widget, key in errors, errors.get(key, ""))
    warn(parent, "\n".join(f"• {m}" for m in errors.values()))


def guarded(func: Callable) -> Callable:
    """Обработчик действия пользователя: ошибки логики и БД показываются сообщением."""
    count = len(inspect.signature(func).parameters) - 1

    @functools.wraps(func)
    def wrapper(self, *args):
        try:
            return func(self, *args[:count])
        except ValidationError as exc:
            warn(self, "\n".join(f"• {m}" for m in exc.errors.values()))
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
    return f"{float(value):.{digits}f}".replace(".", ",")


def fmt_date(value: Optional[date]) -> str:
    return value.strftime("%d.%m.%Y") if value else "—"


def fmt_datetime(value: Optional[datetime]) -> str:
    return value.strftime("%d.%m.%Y %H:%M") if value else "—"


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
            label.setText(text)
        label.setVisible(visible)
    if frame is not None:
        frame.setVisible(visible)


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
        self.init_theme()
        self.setWindowTitle("Легенды Пармы")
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
        self.ui.logout_btn.setText("Войти" if session is None or session.is_guest else "Выйти")
        self.ui.logout_btn.clicked.connect(self.on_logout)
        network().changed.connect(self.apply_network)
        self.apply_network(api.is_online())

    def apply_network(self, online: bool) -> None:
        set_flag(self.ui.status_lb, "online", online)
        mode = "Онлайн" if online else "Офлайн"
        self.ui.role_lb.setText(f"{mode} · {self._role}")
        banner = getattr(self.ui, "offlineBanner", None)
        if banner is not None:
            banner.setVisible(not online)
            self.ui.lbl_offline.setText("Офлайн — внешние сервисы недоступны, данные из локальной базы")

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
