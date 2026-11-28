"""Общая инфраструктура окон: фоновые задачи, режим сети, базовые классы, диалоги, схема маршрута."""
from __future__ import annotations

import functools
import html
import inspect
import logging
import math
import threading
from datetime import date, datetime
from typing import Any, Callable, Optional

from PySide6.QtCore import QObject, QPointF, QRectF, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QBrush, QColor, QFont, QPainter, QPen, QPixmap
from PySide6.QtWidgets import (
    QAbstractItemView,
    QHeaderView,
    QInputDialog,
    QMainWindow,
    QMessageBox,
    QTableWidget,
    QTableWidgetItem,
    QWidget,
)

import api
from connection import DatabaseError
from services import (
    ROLE_GUEST,
    PermissionDenied,
    ServiceError,
    ValidationError,
    get_session,
)

log = logging.getLogger("legends_parma")

COLOR_ONLINE = "#4A6741"
COLOR_OFFLINE = "#B5483A"
COLOR_INVALID = "#B5483A"

STATE_NORMAL, STATE_LOADING, STATE_EMPTY, STATE_ERROR = 0, 1, 2, 3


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
    return f"Непредвиденная ошибка: {error}"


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


def mark_invalid(widget: QWidget, invalid: bool, message: str = "") -> None:
    base = widget.property("_base_style")
    if base is None:
        base = widget.styleSheet()
        widget.setProperty("_base_style", base)
    if invalid:
        selector = widget.metaObject().className()
        widget.setStyleSheet(f"{base} {selector} {{ border: 1px solid {COLOR_INVALID}; }}")
        widget.setToolTip(message)
    else:
        widget.setStyleSheet(base)
        widget.setToolTip("")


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


def pair_html(label: str, value: str) -> str:
    return (
        '<html><head/><body><p><span style=" font-size:11px; color:#6B6560;">'
        f'{html.escape(label)}</span> <span style=" font-size:12px; color:#2C2A26;">'
        f"{html.escape(value)}</span></p></body></html>"
    )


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
    for column in range(table.columnCount()):
        mode = (QHeaderView.ResizeMode.Stretch if column == stretch
                else QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(column, mode)
    header.setMinimumSectionSize(90)
    table.setSortingEnabled(sortable)


def selected_id(table: QTableWidget) -> Optional[int]:
    row = table.currentRow()
    if row < 0 or table.item(row, 0) is None:
        return None
    return table.item(row, 0).data(Qt.ItemDataRole.UserRole)


def fill_table(table: QTableWidget, rows: list[list[SortItem]]) -> None:
    sortable = table.isSortingEnabled()
    column = table.horizontalHeader().sortIndicatorSection()
    order = table.horizontalHeader().sortIndicatorOrder()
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


class BaseWindow(QMainWindow):
    TAB_INDEX: Optional[int] = None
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
        self.setWindowTitle("Легенды Пармы")
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose, True)
        self._silent = False
        self._child: Optional[BaseWindow] = None
        BaseWindow._alive.add(self)
        self.destroyed.connect(functools.partial(BaseWindow._alive.discard, self))
        self._setup_header()
        self._setup_tabs()

    def _setup_header(self) -> None:
        session = get_session()
        self._role = session.role if session else ROLE_GUEST
        self.ui.logout_btn.setText("Войти" if session is None or session.is_guest else "Выйти")
        self.ui.logout_btn.clicked.connect(self.on_logout)
        network().changed.connect(self.apply_network)
        self.apply_network(api.is_online())

    def apply_network(self, online: bool) -> None:
        color = COLOR_ONLINE if online else COLOR_OFFLINE
        self.ui.status_lb.setStyleSheet(f"background-color: {color}; border-radius: 3px;")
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
        self.ui.btnRetry.clicked.connect(self.reload)

    def set_state(self, state: int) -> None:
        self.ui.stateStack.setCurrentIndex(state)

    def load(self, func: Callable, on_ok: Callable[[Any], None], *args: Any) -> None:
        self._load_token += 1
        token = self._load_token
        self.set_state(STATE_LOADING)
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
        self.reload()


class SearchDelay:
    """Запускает reload через 300 мс после последнего ввода в поле поиска."""

    def __init__(self, window: ListWindow, line_edit: QWidget):
        self._timer = QTimer(window)
        self._timer.setSingleShot(True)
        self._timer.setInterval(300)
        self._timer.timeout.connect(window.reload)
        line_edit.textChanged.connect(lambda _text: self._timer.start())


def render_route_map(size: QSize, points: list[dict], nearby: list[dict], note: str) -> QPixmap:
    """Рисует схему маршрута по координатам точек; объекты рядом показываются серыми метками."""
    width, height = max(size.width(), 240), max(size.height(), 160)
    pixmap = QPixmap(width, height)
    pixmap.fill(QColor("#F4F1EA"))
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setPen(QPen(QColor("#D4CBBE"), 1))
    painter.drawRect(0, 0, width - 1, height - 1)

    coords = [(float(p["latitude"]), float(p["longitude"])) for p in points]
    extra = [(float(n["lat"]), float(n["lon"])) for n in nearby]
    if not coords:
        painter.setPen(QColor("#6B6560"))
        painter.drawText(QRectF(0, 0, width, height), Qt.AlignmentFlag.AlignCenter,
                         "У маршрута нет точек для отображения")
        painter.end()
        return pixmap

    everything = coords + extra
    lat0 = sum(c[0] for c in everything) / len(everything)
    kx = math.cos(math.radians(lat0))
    xs = [c[1] * kx for c in everything]
    ys = [c[0] for c in everything]
    span_x = max(max(xs) - min(xs), 1e-6)
    span_y = max(max(ys) - min(ys), 1e-6)
    pad_x, pad_y, footer = 36, 30, 24
    area_w, area_h = width - 2 * pad_x, height - 2 * pad_y - footer
    scale = min(area_w / span_x, area_h / span_y) if len(everything) > 1 else 1
    if len(everything) == 1 or (span_x <= 1e-6 and span_y <= 1e-6):
        scale = 1

    def project(lat: float, lon: float) -> QPointF:
        x = pad_x + area_w / 2 + (lon * kx - (min(xs) + max(xs)) / 2) * scale
        y = pad_y + area_h / 2 - (lat - (min(ys) + max(ys)) / 2) * scale
        return QPointF(x, y)

    small = QFont()
    small.setPointSize(7)
    painter.setFont(small)
    for item in nearby:
        pos = project(float(item["lat"]), float(item["lon"]))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(QColor("#A39E94")))
        painter.drawEllipse(pos, 2.5, 2.5)
        if item.get("name"):
            painter.setPen(QColor("#8A857A"))
            painter.drawText(pos + QPointF(5, 3), str(item["name"])[:22])

    positions = [project(*c) for c in coords]
    painter.setPen(QPen(QColor("#4A6741"), 2))
    for a, b in zip(positions, positions[1:]):
        painter.drawLine(a, b)

    marker_font = QFont()
    marker_font.setPointSize(8)
    marker_font.setBold(True)
    painter.setFont(marker_font)
    for index, pos in enumerate(positions, 1):
        painter.setPen(QPen(QColor("#FFFFFF"), 1.5))
        painter.setBrush(QBrush(QColor("#4A6741")))
        painter.drawEllipse(pos, 9, 9)
        painter.setPen(QColor("#FFFFFF"))
        painter.drawText(QRectF(pos.x() - 9, pos.y() - 9, 18, 18),
                         Qt.AlignmentFlag.AlignCenter, str(index))

    painter.setFont(small)
    painter.setPen(QColor("#6B6560"))
    painter.drawText(QRectF(8, height - footer, width - 16, footer - 4),
                     Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, note)
    painter.end()
    return pixmap
