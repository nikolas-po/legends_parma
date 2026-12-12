"""Легенды Пармы: окна приложения и точка входа."""
from __future__ import annotations

import functools
import json
import logging
import math
import os
import re
import sys
import traceback
from datetime import datetime
from logging.handlers import RotatingFileHandler
from pathlib import Path
from typing import Any, Optional

from PySide6.QtCore import (
    QDate,
    QEvent,
    QObject,
    QRegularExpression,
    QSettings,
    QPointF,
    QRectF,
    Qt,
    QtMsgType,
    QTimer,
    Property,
    qInstallMessageHandler,
)
from PySide6.QtCharts import (
    QAbstractBarSeries, QBarCategoryAxis, QBarSet, QBarSeries, QChart, QValueAxis,
    QPieSeries, QPieSlice,
)
from PySide6.QtGui import (
    QColor, QIcon, QImage, QKeySequence, QMouseEvent, QPainter, QPalette, QPen, QPixmap,
    QRegularExpressionValidator, QShortcut, QWheelEvent,
)
from PySide6.QtWidgets import (
    QAbstractItemView,
    QBoxLayout,
    QApplication,
    QComboBox,
    QDialog,
    QFileDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QListWidgetItem,
    QMainWindow,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

import api
import qrcode
import services
import config
from config import DATA_DIR, REGIONS, SOFT_DELETE_DAYS
from localization import current_language, initialize_language, set_language, tr, tr_fmt
from connection import (
    AuditRepo,
    AdminStatsRepo,
    ChangeQueueRepo,
    DatabaseError,
    NotificationRepo,
    ReserveRepo,
    ReviewRepo,
    RouteRepo,
    TourRepo,
    UserRepo,
    check_mysql_connection,
    init_sqlite,
    start_background_pool,
)
from services import (
    DATASETS,
    EXPORT_FORMATS,
    FORMAT_EXTENSIONS,
    ROLE_ADMIN,
    ROLE_USER,
    ROUTE_TYPES,
    ServiceError,
    get_session,
)
from security import provisioning_uri
import backup_scheduler
import notifier
import secrets_store
from db_dialog import RETRY, SETTINGS, DbConnectionDialog, ask_after_connection_error
from ui.add_review_window_ui import Ui_MainWindow as Ui_AddReview
from ui.audit_log_window_ui import Ui_MainWindow as Ui_Audit
from ui.create_route_window_ui import Ui_MainWindow as Ui_CreateRoute
from ui.create_tour_window_ui import Ui_MainWindow as Ui_CreateTour
from ui.export_data_window_ui import Ui_MainWindow as Ui_Export
from ui.export_gpx_window_ui import Ui_MainWindow as Ui_Gpx
from ui.import_data_window_ui import Ui_MainWindow as Ui_Import
from ui.import_mapping_dialog_ui import Ui_ImportMappingDialog
from ui.admin_stats_dialog_ui import Ui_AdminStatsDialog
from ui.log_viewer_dialog_ui import Ui_LogViewerDialog
from ui.login_window_ui import Ui_LoginWindow
from ui.register_window_ui import Ui_RegWindow
from ui.route_card_window_ui import Ui_mainWindow as Ui_RouteCard
from ui.route_directory_window_ui import Ui_MainWindow as Ui_Routes
from ui.set_api_hash_window_ui import Ui_MainWindow as Ui_Settings
from ui.shortcut_settings_dialog_ui import Ui_ShortcutSettingsDialog
from ui.sinhr_window_ui import Ui_MainWindow as Ui_Sync
from ui.tour_card_window_ui import Ui_MainWindow as Ui_TourCard
from ui.tour_list_window_ui import Ui_MainWindow as Ui_Tours
from ui.totp_dialog_ui import Ui_TotpDialog
from ui.users_window_ui import Ui_MainWindow as Ui_Users
from ui.report_window_ui import Ui_ReportWindow
from ui_common import (
    STATE_EMPTY,
    STATE_NORMAL,
    BaseWindow,
    ListWindow,
    SearchDelay,
    ThemedWindow,
    choose,
    setup_segmented_language_switch,
    confirm,
    current_theme,
    error_text,
    fail,
    fill_table,
    fmt_date,
    fmt_datetime,
    fmt_num,
    guarded,
    info,
    mark_invalid,
    network,
    run_async,
    save_file,
    selected_id,
    set_banner,
    setup_table,
    show_validation,
    stars,
    table_item,
    theme_watcher,
    warn,
)

log = logging.getLogger("legends_parma")

RIGHT = Qt.AlignmentFlag.AlignRight
CENTER = Qt.AlignmentFlag.AlignHCenter
GREY = "#A39E94"


TILE_SIZE = 256
MIN_ZOOM = 3
MAX_ZOOM = 17
SINGLE_POINT_ZOOM = 13
DEFAULT_CENTER = (64.0, 54.0)
DEFAULT_ZOOM = 5
MARKER_RADIUS = 11
TILE_MEMORY_LIMIT = 400
FIT_MARGIN = 80
OFFLINE_NOTE = "Нет соединения: показана схема по координатам точек"


def world_xy(lat: float, lon: float, zoom: int) -> tuple[float, float]:
    size = TILE_SIZE * 2 ** zoom
    sin_lat = math.sin(math.radians(max(-85.0511, min(85.0511, lat))))
    x = (lon + 180.0) / 360.0 * size
    y = (0.5 - math.log((1 + sin_lat) / (1 - sin_lat)) / (4 * math.pi)) * size
    return x, y


def lat_lon(x: float, y: float, zoom: int) -> tuple[float, float]:
    size = TILE_SIZE * 2 ** zoom
    lon = x / size * 360.0 - 180.0
    lat = math.degrees(math.atan(math.sinh(math.pi - 2 * math.pi * y / size)))
    return lat, lon


def _color_property(name: str, role: QPalette.ColorRole) -> Property:
    """Цвет, задаваемый из QSS (qproperty-<name>); без QSS берётся из палитры."""

    def getter(self: "MapView") -> QColor:
        return self._colors.get(name) or QColor(self.palette().color(role))

    def setter(self: "MapView", value: QColor) -> None:
        self._colors[name] = QColor(value)
        self.update()

    return Property(QColor, getter, setter)


class MapView(QWidget):
    """Карта маршрута: плитки OpenStreetMap, точки и линия маршрута. Цвета задаются в QSS окна (qproperty-*)."""

    mapBackground = _color_property("mapBackground", QPalette.ColorRole.Base)
    trackColor = _color_property("trackColor", QPalette.ColorRole.Highlight)
    markerColor = _color_property("markerColor", QPalette.ColorRole.Highlight)
    markerTextColor = _color_property("markerTextColor", QPalette.ColorRole.HighlightedText)
    markerBorderColor = _color_property("markerBorderColor", QPalette.ColorRole.Base)
    poiColor = _color_property("poiColor", QPalette.ColorRole.Mid)
    noteColor = _color_property("noteColor", QPalette.ColorRole.Text)
    noteBackground = _color_property("noteBackground", QPalette.ColorRole.Base)

    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self._colors: dict[str, QColor] = {}
        self._points: list[dict] = []
        self._nearby: list[dict] = []
        self._zoom = DEFAULT_ZOOM
        self._center = DEFAULT_CENTER
        self._tiles: dict[tuple, QPixmap] = {}
        self._loading: set[tuple] = set()
        self._failed: set[tuple] = set()
        self._fit_pending = True
        self._drag: Optional[tuple[QPointF, tuple[float, float]]] = None
        self.setMouseTracking(True)
        self.setCursor(Qt.CursorShape.OpenHandCursor)
        self.setMinimumSize(240, 180)

    def set_points(self, points: list[dict]) -> None:
        signature = [(p["latitude"], p["longitude"]) for p in points]
        if signature != [(p["latitude"], p["longitude"]) for p in self._points]:
            self._fit_pending = True
        self._points = points
        self._failed.clear()
        self.update()

    def set_nearby(self, nearby: list[dict]) -> None:
        self._nearby = nearby
        self.update()

    def _fit(self) -> None:
        coords = [(float(p["latitude"]), float(p["longitude"])) for p in self._points]
        if not coords:
            self._center, self._zoom = DEFAULT_CENTER, DEFAULT_ZOOM
            return
        lats, lons = [c[0] for c in coords], [c[1] for c in coords]
        south, north, west, east = min(lats), max(lats), min(lons), max(lons)
        self._center = ((south + north) / 2, (west + east) / 2)
        if south == north and west == east:
            self._zoom = SINGLE_POINT_ZOOM
            return
        width, height = max(self.width() - FIT_MARGIN, 1), max(self.height() - FIT_MARGIN, 1)
        for zoom in range(MAX_ZOOM, MIN_ZOOM - 1, -1):
            x0, y0 = world_xy(north, west, zoom)
            x1, y1 = world_xy(south, east, zoom)
            if x1 - x0 <= width and y1 - y0 <= height:
                self._zoom = zoom
                return
        self._zoom = MIN_ZOOM

    def _origin(self) -> tuple[float, float]:
        cx, cy = world_xy(self._center[0], self._center[1], self._zoom)
        return cx - self.width() / 2, cy - self.height() / 2

    def _request_tile(self, key: tuple) -> None:
        if key in self._loading or key in self._failed:
            return
        self._loading.add(key)
        run_async(api.fetch_tile, functools.partial(self._tile_done, key), *key)

    def _tile_done(self, key: tuple, data: Optional[bytes], error: Optional[Exception]) -> None:
        self._loading.discard(key)
        pixmap = QPixmap()
        if data and pixmap.loadFromData(data):
            if len(self._tiles) > TILE_MEMORY_LIMIT:
                self._tiles.clear()
            self._tiles[key] = pixmap
            self.update()
        else:
            self._failed.add(key)
            self.update()

    def _screen(self, lat: float, lon: float, origin: tuple[float, float]) -> QPointF:
        x, y = world_xy(lat, lon, self._zoom)
        return QPointF(x - origin[0], y - origin[1])

    def paintEvent(self, event) -> None:
        if self._fit_pending and self.width() > 1:
            self._fit_pending = False
            self._fit()
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.fillRect(self.rect(), self.mapBackground)
        left, top = self._origin()
        zoom, count = self._zoom, 2 ** self._zoom
        first_x, last_x = math.floor(left / TILE_SIZE), math.floor((left + self.width()) / TILE_SIZE)
        first_y, last_y = max(math.floor(top / TILE_SIZE), 0), min(math.floor((top + self.height()) / TILE_SIZE), count - 1)
        missing = []
        for tile_y in range(first_y, last_y + 1):
            for tile_x in range(first_x, last_x + 1):
                key = (zoom, tile_x % count, tile_y)
                pixmap = self._tiles.get(key)
                if pixmap is not None:
                    painter.drawPixmap(round(tile_x * TILE_SIZE - left), round(tile_y * TILE_SIZE - top), pixmap)
                else:
                    centre = (tile_x + 0.5) * TILE_SIZE - left - self.width() / 2, (tile_y + 0.5) * TILE_SIZE - top - self.height() / 2
                    missing.append((centre[0] ** 2 + centre[1] ** 2, key))
        for _distance, key in sorted(missing):
            self._request_tile(key)
        origin = (left, top)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(self.poiColor)
        for item in self._nearby:
            position = self._screen(float(item["lat"]), float(item["lon"]), origin)
            painter.drawEllipse(position, 3.0, 3.0)
        positions = [self._screen(float(p["latitude"]), float(p["longitude"]), origin) for p in self._points]
        painter.setPen(QPen(self.trackColor, 3))
        for start, end in zip(positions, positions[1:]):
            painter.drawLine(start, end)
        for number, position in enumerate(positions, 1):
            painter.setPen(QPen(self.markerBorderColor, 2))
            painter.setBrush(self.markerColor)
            painter.drawEllipse(position, MARKER_RADIUS, MARKER_RADIUS)
            painter.setPen(self.markerTextColor)
            painter.drawText(
                QRectF(position.x() - MARKER_RADIUS, position.y() - MARKER_RADIUS,
                       2 * MARKER_RADIUS, 2 * MARKER_RADIUS),
                Qt.AlignmentFlag.AlignCenter, str(number),
            )
        self._draw_note(painter)
        painter.end()

    def _draw_note(self, painter: QPainter) -> None:
        if self._tiles or len(self._failed) < 3:
            text = api.tile_attribution()
        elif api.is_online():
            text = f"Карта недоступна ({api.tile_last_error() or 'нет ответа'}): показана схема по координатам точек"
        else:
            text = OFFLINE_NOTE
        metrics = painter.fontMetrics()
        width, height = metrics.horizontalAdvance(text) + 12, metrics.height() + 4
        box = QRectF(self.width() - width - 6, self.height() - height - 6, width, height)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(self.noteBackground)
        painter.setOpacity(0.85)
        painter.drawRect(box)
        painter.setOpacity(1.0)
        painter.setPen(self.noteColor)
        painter.drawText(box, Qt.AlignmentFlag.AlignCenter, text)

    def _zoom_at(self, position: QPointF, delta: int) -> None:
        new_zoom = max(MIN_ZOOM, min(MAX_ZOOM, self._zoom + delta))
        if new_zoom == self._zoom:
            return
        left, top = self._origin()
        lat, lon = lat_lon(left + position.x(), top + position.y(), self._zoom)
        self._zoom = new_zoom
        x, y = world_xy(lat, lon, new_zoom)
        self._center = lat_lon(x - position.x() + self.width() / 2, y - position.y() + self.height() / 2, new_zoom)
        self._failed.clear()
        self.update()

    def wheelEvent(self, event: QWheelEvent) -> None:
        delta = event.angleDelta().y()
        if delta:
            self._zoom_at(event.position(), 1 if delta > 0 else -1)

    def mouseDoubleClickEvent(self, event: QMouseEvent) -> None:
        self._zoom_at(event.position(), 1)

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self._drag = (event.position(), world_xy(self._center[0], self._center[1], self._zoom))
            self._failed.clear()
            self.setCursor(Qt.CursorShape.ClosedHandCursor)

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        if self._drag is not None:
            start, (cx, cy) = self._drag
            shift = event.position() - start
            self._center = lat_lon(cx - shift.x(), cy - shift.y(), self._zoom)
            self.update()
            return
        self.setToolTip(self._marker_at(event.position()))

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        self._drag = None
        self.setCursor(Qt.CursorShape.OpenHandCursor)

    def _marker_at(self, position: QPointF) -> str:
        origin = self._origin()
        for number, point in enumerate(self._points, 1):
            marker = self._screen(float(point["latitude"]), float(point["longitude"]), origin)
            if (marker - position).manhattanLength() <= MARKER_RADIUS * 1.5:
                return f"{number}. {point['name']}"
        return ""


class LoginWindow(ThemedWindow):
    def __init__(self) -> None:
        super().__init__()
        self.ui = Ui_LoginWindow()
        self.ui.setupUi(self)
        self.restore_saved_geometry()
        self.init_theme()
        self.setWindowTitle(tr("Легенды Пармы — вход"))
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose, True)
        ui = self.ui
        segment = setup_segmented_language_switch(
            ui.languageSwitch, lambda language: self.change_language(language)
        )
        segment.select(current_language(), False)
        ui.languageRu = segment.ru
        ui.languageEn = segment.en
        ui.passw_in.setEchoMode(QLineEdit.EchoMode.Password)
        remembered_login, remembered_password = services.remembered_credentials()
        remembered = remembered_login
        if remembered:
            ui.login_in.setText(remembered)
            ui.checkBox_remember.setChecked(True)
        if remembered_password:
            ui.passw_in.setText(remembered_password)
        ui.login_btn.clicked.connect(self.do_login)
        ui.login_in.returnPressed.connect(ui.passw_in.setFocus)
        ui.passw_in.returnPressed.connect(self.do_login)
        ui.login_in.textChanged.connect(self.clear_error)
        ui.passw_in.textChanged.connect(self.clear_error)
        ui.guest_btn.clicked.connect(self.do_guest)
        ui.reg_btn.clicked.connect(self.open_register)

    def clear_error(self, *_args: Any) -> None:
        self.ui.lbl_error.hide()

    def show_error(self, text: str) -> None:
        self.ui.lbl_error.setText(tr(text))
        self.ui.lbl_error.show()

    def set_busy(self, busy: bool) -> None:
        for widget in (self.ui.login_btn, self.ui.guest_btn, self.ui.reg_btn):
            widget.setEnabled(not busy)
        self.ui.languageRu.setEnabled(not busy)
        self.ui.languageEn.setEnabled(not busy)
        self.ui.login_btn.setText(tr("Проверка…" if busy else "Войти"))

    def change_language(self, language: str) -> None:
        set_language(QApplication.instance(), language)
        self.ui.retranslateUi(self)
        self.setWindowTitle(tr("Легенды Пармы — вход"))
        self.clear_error()

    def do_login(self) -> None:
        ui = self.ui
        login, password = ui.login_in.text().strip(), ui.passw_in.text()
        mark_invalid(ui.login_in, not login, "Введите логин")
        mark_invalid(ui.passw_in, not password, "Введите пароль")
        if not login or not password:
            self.show_error("Введите логин и пароль")
            return
        self.ui.lbl_error.hide()
        self.set_busy(True)
        run_async(services.authenticate, self._login_done, login, password)

    def _login_done(self, challenge: Any, error: Optional[Exception]) -> None:
        self.set_busy(False)
        ui = self.ui
        if error is not None:
            if isinstance(error, DatabaseError):
                if "Структура базы данных не соответствует текущей версии приложения" in str(error):
                    self.show_error(error_text(error))
                    return
                if confirm(self, tr_fmt("{error}.\nДанные не изменены.", error=error), "Нет подключения к базе данных",
                           yes="Повторить", no="Отмена"):
                    self.do_login()
                return
            mark_invalid(ui.passw_in, True)
            ui.passw_in.clear()
            self.show_error(error_text(error))
            return
        if not isinstance(challenge, services.LoginChallenge):
            self.show_error(tr("Не удалось начать проверку входа"))
            return
        dialog = TotpDialog(challenge, self)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            ui.passw_in.clear()
            self.show_error(tr("Для входа подтвердите код из приложения-аутентификатора."))
            return
        mark_invalid(ui.login_in, False)
        mark_invalid(ui.passw_in, False)
        authenticated_session = dialog.authenticated_session
        if ui.checkBox_remember.isChecked():
            if authenticated_session is not None and authenticated_session.role == ROLE_USER:
                services.remember_credentials(ui.login_in.text().strip(), ui.passw_in.text())
            else:
                services.remember_credentials(None, None)
        else:
            services.remember_credentials(None, None)
        ui.passw_in.clear()
        open_main_window(self)

    def do_guest(self) -> None:
        services.guest_session()
        open_main_window(self)

    def open_register(self) -> None:
        self._register_window = RegisterWindow(self)
        self._register_window.show()
        self.hide()


class TotpDialog(QDialog):
    def __init__(self, challenge: services.LoginChallenge, parent: QWidget) -> None:
        super().__init__(parent)
        self._challenge = challenge
        self._secret = None if challenge.totp_enabled else services.new_totp_secret()
        self._busy = False
        self.authenticated_session = None
        self.ui = Ui_TotpDialog()
        self.ui.setupUi(self)
        self.setProperty("theme", current_theme())
        self.ui.input_code.setValidator(
            QRegularExpressionValidator(QRegularExpression(r"\d{0,6}"), self)
        )
        self.ui.input_code.returnPressed.connect(self.verify)
        self.ui.btn_verify.clicked.connect(self.verify)
        self.ui.btn_cancel.clicked.connect(self.reject)
        self.ui.btn_copy.clicked.connect(self.copy_setup_key)
        if challenge.totp_enabled:
            self.ui.lbl_setup_hint.hide()
            self.ui.lbl_secret.hide()
            self.ui.btn_copy.hide()
        else:
            self.ui.lbl_title.setText(tr("Защитите аккаунт приложением-аутентификатором"))
            self.ui.lbl_instructions.setText(
                tr("Добавьте аккаунт в Google Authenticator или совместимом приложении, затем введите код.")
            )
            self.ui.lbl_setup_hint.setText(
                tr("Отсканируйте QR-код приложением-аутентификатором или введите ключ вручную.")
            )
            self.ui.lbl_secret.setText(self._secret)
            self.ui.lbl_qr.setPixmap(self._make_qr_pixmap(
                provisioning_uri(
                    self._secret,
                    challenge.session.login,
                    issuer=tr("Легенды Пармы"),
                )
            ))
        if challenge.totp_enabled:
            self.ui.lbl_qr.hide()
        self.setWindowTitle(tr("Двухфакторная аутентификация"))

    @staticmethod
    def _make_qr_pixmap(uri: str) -> QPixmap:
        qr = qrcode.QRCode(
            error_correction=qrcode.constants.ERROR_CORRECT_M,
            border=4,
        )
        qr.add_data(uri)
        qr.make(fit=True)
        matrix = qr.get_matrix()
        module_size = 5
        image = QImage(
            len(matrix) * module_size,
            len(matrix) * module_size,
            QImage.Format.Format_RGB32,
        )
        image.fill(QColor("#FFFFFF"))
        painter = QPainter(image)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor("#000000"))
        for row, values in enumerate(matrix):
            for column, dark in enumerate(values):
                if dark:
                    painter.drawRect(
                        column * module_size,
                        row * module_size,
                        module_size,
                        module_size,
                    )
        painter.end()
        return QPixmap.fromImage(image).scaled(
            220,
            220,
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.FastTransformation,
        )

    def copy_setup_key(self) -> None:
        if self._secret:
            QApplication.clipboard().setText(self._secret)

    def verify(self) -> None:
        code = self.ui.input_code.text().strip()
        if not re.fullmatch(r"\d{6}", code):
            self.ui.lbl_error.setText(tr("Введите ровно шесть цифр"))
            self.ui.lbl_error.show()
            return
        self._busy = True
        self.ui.btn_verify.setEnabled(False)
        self.ui.btn_cancel.setEnabled(False)
        run_async(
            services.complete_two_factor_login,
            self._verification_done,
            self._challenge,
            code,
            self._secret,
        )

    def _verification_done(self, session: Any, error: Optional[Exception]) -> None:
        self._busy = False
        self.ui.btn_verify.setEnabled(True)
        self.ui.btn_cancel.setEnabled(True)
        if error is not None:
            self.ui.lbl_error.setText(error_text(error))
            self.ui.lbl_error.show()
            self.ui.input_code.clear()
            self.ui.input_code.setFocus()
            return
        self.authenticated_session = session
        self.accept()

    def closeEvent(self, event) -> None:
        if self._busy:
            event.ignore()
            return
        super().closeEvent(event)

    def reject(self) -> None:
        if not self._busy:
            super().reject()


class RegisterWindow(ThemedWindow):
    def __init__(self, login_window: LoginWindow) -> None:
        super().__init__()
        self._login_window = login_window
        self.ui = Ui_RegWindow()
        self.ui.setupUi(self)
        self.restore_saved_geometry()
        self.init_theme()
        self.setWindowTitle(tr("Легенды Пармы — регистрация"))
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose, True)
        ui = self.ui
        ui.passw_in.setEchoMode(QLineEdit.EchoMode.Password)
        ui.passw_in_2.setEchoMode(QLineEdit.EchoMode.Password)
        ui.reg_btn_2.clicked.connect(self.do_register)
        ui.log_btn.clicked.connect(self.close)
        ui.passw_in_2.returnPressed.connect(self.do_register)

    @guarded
    def do_register(self) -> None:
        ui = self.ui
        fields = {"login": ui.login_in, "name": ui.name_in,
                  "password": ui.passw_in, "password2": ui.passw_in_2}
        login = ui.login_in.text().strip()
        try:
            services.register_user(
                login, ui.name_in.text(), ui.passw_in.text(), ui.passw_in_2.text()
            )
        except services.ValidationError as exc:
            for key, widget in fields.items():
                mark_invalid(widget, key in exc.errors, exc.errors.get(key, ""))
            ui.lbl_error.setText("\n".join(tr(message) for message in exc.errors.values()))
            ui.lbl_error.show()
            return
        show_validation_reset(fields)
        ui.lbl_error.hide()
        info(self, "Регистрация выполнена. Теперь можно войти.")
        self._login_window.ui.login_in.setText(login)
        self._login_window.ui.passw_in.clear()
        self.close()

    def closeEvent(self, event) -> None:
        self._login_window.show()
        super().closeEvent(event)


def show_validation_reset(fields: dict) -> None:
    for widget in fields.values():
        mark_invalid(widget, False)


ROUTE_FILTER_DEFAULTS: dict[str, Any] = {
    "search": "",
    "route_type": "",
    "region": "",
    "show_deleted": False,
}


def bind_combo_values(combo: Any, values: dict[str, str]) -> None:
    """Привязывает значения словаря к элементам комбобокса по порядку подписей в .ui.

    Подписи в английском интерфейсе переводятся, поэтому по тексту значение не находим — только по элементу.
    """
    labels = [combo.itemText(i) for i in range(combo.count())]
    if len(labels) != len(values):
        raise RuntimeError(f"В форме {len(labels)} вариантов, в словаре {len(values)}")
    for index, value in enumerate(values.values()):
        combo.setItemData(index, value)


def route_filter_preferences(settings: Optional[QSettings] = None) -> dict[str, Any]:
    stored = (settings or QSettings()).value("filters/routes", {})
    if not isinstance(stored, dict):
        stored = {}
    deleted = stored.get("show_deleted", False)
    if isinstance(deleted, str):
        deleted = deleted.casefold() in ("1", "true", "yes")
    return {
        "search": str(stored.get("search", "")),
        "route_type": str(stored.get("route_type", "")),
        "region": str(stored.get("region", "")),
        "show_deleted": bool(deleted),
    }


def save_route_filter_preferences(
    filters: dict[str, Any], settings: Optional[QSettings] = None
) -> None:
    normalized = {
        "search": str(filters.get("search", "")).strip(),
        "route_type": str(filters.get("route_type", "")),
        "region": str(filters.get("region", "")),
        "show_deleted": bool(filters.get("show_deleted", False)),
    }
    (settings or QSettings()).setValue("filters/routes", normalized)


def import_mapping_preferences(
    dataset: str, settings: Optional[QSettings] = None
) -> dict[str, str]:
    if dataset not in services.IMPORT_FIELDS:
        raise ValueError("Неизвестный набор данных")
    stored = (settings or QSettings()).value(f"import/mappings/{dataset}", {})
    if not isinstance(stored, dict):
        return {}
    return {
        target: source
        for target, source in stored.items()
        if target in services.IMPORT_FIELDS[dataset] and isinstance(source, str)
    }


def save_import_mapping_preferences(
    dataset: str, mapping: dict[str, str], settings: Optional[QSettings] = None
) -> None:
    if dataset not in services.IMPORT_FIELDS:
        raise ValueError("Неизвестный набор данных")
    if any(target not in services.IMPORT_FIELDS[dataset] for target in mapping):
        raise ValueError("Сопоставление содержит неизвестное поле")
    (settings or QSettings()).setValue(f"import/mappings/{dataset}", mapping)


def export_template_preferences(
    dataset: str, settings: Optional[QSettings] = None
) -> dict[str, Any]:
    if dataset not in DATASETS:
        raise ValueError("Неизвестный набор данных")
    stored = (settings or QSettings()).value(f"export/templates/{dataset}", {})
    if not isinstance(stored, dict) or not stored:
        return {}
    valid_columns = {field for field, _label in DATASETS[dataset]["columns"]}
    columns = stored.get("columns", [])
    if not isinstance(columns, list):
        columns = []
    return {
        "format": stored.get("format") if stored.get("format") in EXPORT_FORMATS else None,
        "columns": [
            column for column in columns
            if isinstance(column, str) and column in valid_columns
        ],
        "encoding": (
            stored.get("encoding")
            if stored.get("encoding") in services.CSV_ENCODINGS.values()
            else "utf-8-sig"
        ),
        "delimiter": (
            stored.get("delimiter")
            if stored.get("delimiter") in services.CSV_DELIMITERS.values()
            else ";"
        ),
        "selected_only": bool(stored.get("selected_only", False)),
    }


def save_export_template_preferences(
    dataset: str, template: dict[str, Any], settings: Optional[QSettings] = None
) -> None:
    if dataset not in DATASETS:
        raise ValueError("Неизвестный набор данных")
    valid_columns = {field for field, _label in DATASETS[dataset]["columns"]}
    columns = template.get("columns", [])
    if not isinstance(columns, list):
        raise ValueError("Список колонок шаблона задан неверно")
    if any(not isinstance(column, str) or column not in valid_columns for column in columns):
        raise ValueError("Шаблон содержит неизвестную колонку")
    export_format = template.get("format")
    if export_format not in EXPORT_FORMATS:
        raise ValueError("Неизвестный формат экспорта")
    encoding = template.get("encoding", "utf-8-sig")
    delimiter = template.get("delimiter", ";")
    selected_only = template.get("selected_only", False)
    if encoding not in services.CSV_ENCODINGS.values():
        raise ValueError("Неподдерживаемая кодировка CSV")
    if delimiter not in services.CSV_DELIMITERS.values():
        raise ValueError("Неподдерживаемый разделитель CSV")
    if not isinstance(selected_only, bool):
        raise ValueError("Флаг выбранных строк задан неверно")
    (settings or QSettings()).setValue(
        f"export/templates/{dataset}",
        {
            "format": export_format,
            "columns": list(dict.fromkeys(columns)),
            "encoding": encoding,
            "delimiter": delimiter,
            "selected_only": selected_only,
        },
    )


LAST_ROUTE_FILTERS: dict[str, Any] = route_filter_preferences()
LAST_SELECTED_ROUTE_IDS: list[int] = []


def _on_update_checked(window, result, error):
    """Колбэк фоновой проверки обновлений: показывает toast при наличии новой версии."""
    if error is not None or result is None:
        return
    if result.get("has_update"):
        latest = result.get("latest_version", "")
        info(
            window,
            tr("Доступна новая версия {version}").format(version=latest),
            tr("Обновление"),
        )


def open_main_window(source: QMainWindow) -> None:
    window = RouteDirectoryWindow()
    window.showMaximized()
    source.close()
    # Фоновая проверка обновлений (не блокирует UI)
    run_async(api.check_for_updates, lambda result, error: _on_update_checked(window, result, error))


class RouteDirectoryWindow(ListWindow):
    TAB_INDEX = 0
    WATCH_TABLES = ("route", "review")

    def __init__(self) -> None:
        super().__init__(Ui_Routes)
        ui = self.ui
        session = get_session()
        self._routes: dict[int, dict] = {}
        self._page_routes: list[dict] = []   # только текущая страница: остальное читается из БД
        self._total = 0
        self._page_count = 1
        self._page = 0
        self._page_size = 100
        self._query_key: Optional[tuple] = None
        self._pending_region = ""
        self._can_write = bool(session and not session.is_guest)
        self._previous_page = ui.btn_previous_page
        self._next_page = ui.btn_next_page
        setup_table(ui.tableWidget, sortable=True)
        ui.tableWidget.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self._previous_page.clicked.connect(lambda: self.change_page(-1))
        self._next_page.clicked.connect(lambda: self.change_page(1))
        ui.typeSelect.addItems(ROUTE_TYPES)
        ui.chk_deleted.setVisible(bool(session and session.is_admin))
        saved = route_filter_preferences()
        ui.searchInput.setText(saved["search"])
        if saved["route_type"] in ROUTE_TYPES:
            ui.typeSelect.setCurrentText(saved["route_type"])
        self._pending_region = saved["region"]
        ui.chk_deleted.setChecked(saved["show_deleted"] and ui.chk_deleted.isVisible())
        ui.btn_add_route.setVisible(self._can_write)
        ui.btn_edit.setVisible(self._can_write)
        ui.btn_delete.setVisible(self._can_write)
        ui.btn_open.clicked.connect(self.open_card)
        ui.btn_edit.clicked.connect(self.edit_route)
        ui.btn_delete.clicked.connect(self.delete_or_restore)
        ui.btn_add_route.clicked.connect(self.add_route)
        ui.btn_reset.clicked.connect(self.reset_filters)
        ui.tableWidget.itemSelectionChanged.connect(self.on_select)
        ui.tableWidget.cellDoubleClicked.connect(lambda *_: self.open_card())
        ui.typeSelect.currentIndexChanged.connect(lambda _i: self.filters_changed())
        ui.regionSelect.currentIndexChanged.connect(lambda _i: self.filters_changed())
        ui.chk_deleted.toggled.connect(lambda _c: self.filters_changed())
        self._search = SearchDelay(self, ui.searchInput)
        bind_shortcut(self, "find", ui.searchInput.setFocus)
        self.on_select()
        self.reload()

    def filters(self) -> dict:
        ui = self.ui
        current = {
            "search": ui.searchInput.text().strip(),
            "route_type": ui.typeSelect.currentText() if ui.typeSelect.currentIndex() > 0 else "",
            "region": (
                ui.regionSelect.currentText()
                if ui.regionSelect.currentIndex() > 0 else self._pending_region
            ),
            "show_deleted": ui.chk_deleted.isVisible() and ui.chk_deleted.isChecked(),
        }
        LAST_ROUTE_FILTERS.update(current)
        save_route_filter_preferences(current)
        return current

    @staticmethod
    def fetch(filters: dict) -> dict:
        return RouteRepo.catalog(**filters)

    def reload(self) -> None:
        filters = self.filters()
        key = tuple(sorted(filters.items()))
        if key != self._query_key:
            # Другие фильтры (в том числе поиск по таймеру) — начинаем с первой страницы
            self._page = 0
            self._query_key = key
        self.load(self.fetch, self.show_routes, {**filters, "page": self._page, "page_size": self._page_size})

    def filters_changed(self) -> None:
        LAST_SELECTED_ROUTE_IDS.clear()
        self._page = 0
        self.reload()

    def change_page(self, delta: int) -> None:
        self._page += delta
        self.reload()

    def show_routes(self, data: dict) -> None:
        ui = self.ui
        self.update_regions(data["regions"])
        self._page = data["page"]
        self._page_count = data["page_count"]
        self._total = data["total"]
        self._page_routes = data["routes"]
        self._routes = {r["id"]: r for r in self._page_routes}
        self.render_routes()
        if not self._total:
            filtered = any(self.filters().values())
            ui.lblEmptyTitle.setText(tr("Ничего не найдено" if filtered else "Маршрутов пока нет"))
            ui.lblEmptySub.setText(
                tr("Измените фильтры")
                if filtered else tr("Добавьте первый маршрут кнопкой «+ Новый маршрут»")
            )
            fill_table(ui.tableWidget, [])
            self.on_select()
            self.set_state(STATE_EMPTY)
            return
        self.set_state(STATE_NORMAL)

    def render_routes(self) -> None:
        ui = self.ui
        routes = self._page_routes
        page_count = self._page_count
        rows = []
        if not routes:
            ui.footerLabel.setText(tr("Показано 0 из 0"))
            self._previous_page.setEnabled(False)
            self._next_page.setEnabled(False)
            fill_table(ui.tableWidget, [])
            self.on_select()
            return
        start = self._page * self._page_size + 1
        end = start + len(routes) - 1
        ui.footerLabel.setText(
            tr("Показано {start}–{end} из {total} · Страница {page} из {pages}").format(
                start=start, end=end, total=self._total,
                page=self._page + 1, pages=page_count,
            )
        )
        self._previous_page.setEnabled(self._page > 0)
        self._next_page.setEnabled(self._page + 1 < page_count)
        for route in routes:
            deleted = bool(route["is_deleted"])
            rating = float(route["avg_rating"])
            cells = [
                table_item(route["name"] + (f" ({tr('удалён')})" if deleted else ""), route["name"].casefold(), route["id"]),
                table_item(tr(route["route_type"])),
                table_item(fmt_num(route["distance_km"]), float(route["distance_km"]), align=RIGHT),
                table_item(fmt_num(route["duration_h"]), float(route["duration_h"]), align=RIGHT),
                table_item(route["region"]),
                table_item(fmt_num(rating) if rating else "—", rating, align=CENTER),
            ]
            if deleted:
                for cell in cells:
                    cell.setForeground(Qt.GlobalColor.gray)
            rows.append(cells)
        fill_table(ui.tableWidget, rows)
        self.on_select()

    def update_regions(self, regions: list[str]) -> None:
        combo = self.ui.regionSelect
        current = combo.currentText() if combo.currentIndex() > 0 else self._pending_region
        combo.blockSignals(True)
        while combo.count() > 1:
            combo.removeItem(1)
        combo.addItems(regions)
        index = combo.findText(current) if current else 0
        combo.setCurrentIndex(max(index, 0))
        combo.blockSignals(False)
        if combo.currentIndex() > 0:
            self._pending_region = ""

    def reset_filters(self) -> None:
        ui = self.ui
        for widget in (ui.searchInput, ui.typeSelect, ui.regionSelect, ui.chk_deleted):
            widget.blockSignals(True)
        ui.searchInput.clear()
        ui.typeSelect.setCurrentIndex(0)
        ui.regionSelect.setCurrentIndex(0)
        ui.chk_deleted.setChecked(False)
        for widget in (ui.searchInput, ui.typeSelect, ui.regionSelect, ui.chk_deleted):
            widget.blockSignals(False)
        self.reload()

    def current_route(self) -> Optional[dict]:
        route_id = selected_id(self.ui.tableWidget)
        return self._routes.get(route_id) if route_id is not None else None

    def on_select(self) -> None:
        selected_ids = []
        for index in self.ui.tableWidget.selectionModel().selectedRows(0):
            item = self.ui.tableWidget.item(index.row(), 0)
            route_id = item.data(Qt.ItemDataRole.UserRole) if item else None
            if isinstance(route_id, int):
                selected_ids.append(route_id)
        LAST_SELECTED_ROUTE_IDS[:] = selected_ids
        ui = self.ui
        route = self.current_route()
        session = get_session()
        ui.lbl_name.setTextFormat(Qt.TextFormat.PlainText)
        ui.lbl_name.setText(f"{tr('Название')}: {route['name'] if route else '—'}")
        ui.lbl_type.setText(f"{tr('Тип')}: {tr(route['route_type']) if route else '—'}")
        ui.lbl_length.setText(
            f"{tr('Протяжённость')}: {tr_fmt('{km} км', km=fmt_num(route['distance_km'])) if route else '—'}"
        )
        ui.btn_open.setEnabled(route is not None)
        deleted = bool(route and route["is_deleted"])
        can_edit = bool(route and session and session.can_edit_route(route["user_account_id"]))
        can_restore = bool(deleted and session and session.is_admin)
        ui.btn_edit.setEnabled(can_edit and not deleted)
        ui.btn_delete.setText(tr("Восстановить" if deleted else "Удалить"))
        ui.btn_delete.setEnabled(can_restore if deleted else can_edit)

    @guarded
    def open_card(self) -> None:
        route = self.current_route()
        if route:
            self.open_child(RouteCardWindow(route["id"]))

    @guarded
    def add_route(self) -> None:
        self.open_child(CreateRouteWindow())

    @guarded
    def edit_route(self) -> None:
        route = self.current_route()
        if route:
            self.open_child(CreateRouteWindow(route["id"]))

    @guarded
    def delete_or_restore(self) -> None:
        route = self.current_route()
        if not route:
            return
        session = get_session()
        if route["is_deleted"]:
            services.restore_route(session, route)
            info(self, "Маршрут восстановлен")
        else:
            if not confirm(
                self,
                tr_fmt("Маршрут «{name}» будет перемещён в корзину и удалён окончательно через {days} дней. Продолжить?",
                       name=route['name'], days=SOFT_DELETE_DAYS),
                "Удаление маршрута",
            ):
                return
            if services.delete_route(session, route):
                info(self, "Маршрут перемещён в корзину")
            else:
                info(self, QUEUED_ROUTE_DELETE_TEXT, "Сохранено на этом компьютере")
        self.reload()


def fetch_route_card(route_id: int) -> dict:
    return {
        "route": RouteRepo.get(route_id),
        "points": RouteRepo.get_points(route_id),
        "reviews": ReviewRepo.list_for_route(route_id),
    }


def fetch_photo_files(lat: float, lon: float, query: str) -> dict:
    """Список фото Wikimedia Commons вместе с загруженными изображениями."""
    result = api.fetch_wikimedia_photos(lat, lon, query)
    loaded = []
    for photo in result.get("photos", []):
        data = api.fetch_image(photo["thumb"]) if photo.get("thumb") else None
        if data:
            loaded.append((photo, data))
    return {"photos": loaded, "source": result.get("source"), "error": result.get("error")}


class RouteCardWindow(BaseWindow):
    WATCH_TABLES = ("route", "point", "point_route", "review", "user_account", "reserve")

    def __init__(self, route_id: int) -> None:
        super().__init__(Ui_RouteCard, nested=True)
        self.route_id = route_id
        self._route: Optional[dict] = None
        self._points: list[dict] = []
        self._wiki_text = ""
        self._wiki_title = ""
        self._external_loaded = False
        ui = self.ui
        ui.lbl_p1_coords.hide()
        ui.lbl_p2_name.hide()
        ui.lbl_p2_coords.hide()
        ui.lbl_review_author.hide()
        ui.point2Frame.hide()
        ui.list_photos.hide()
        ui.list_photos.itemDoubleClicked.connect(self.view_photo)
        placeholder = ui.map_view
        ui.map_view = MapView()
        ui.map_view.setObjectName("map_view")
        placeholder.parentWidget().layout().replaceWidget(placeholder, ui.map_view)
        placeholder.deleteLater()
        zone = ui.mapFrame.parentWidget().layout()
        zone.setStretch(0, 3)
        zone.setStretch(1, 5)
        ui.lbl_temp.setText("—")
        ui.lbl_weather_desc.setText(tr("Загрузка…"))
        ui.lbl_weather_cache.setText("")
        ui.btn_back.clicked.connect(self.close)
        ui.btn_edit.clicked.connect(self.edit_route)
        ui.btn_delete.clicked.connect(self.delete_or_restore)
        ui.btn_export.clicked.connect(self.export_gpx)
        ui.btn_schedule.clicked.connect(self.schedule_tour)
        ui.btn_leave_review.clicked.connect(self.leave_review)
        ui.btn_update_weather.clicked.connect(self.update_weather)
        self.apply_rights(None)
        self.reload()

    def reload(self) -> None:
        run_async(fetch_route_card, self.loaded, self.route_id)

    def refresh(self) -> None:
        self.reload()

    def apply_rights(self, route: Optional[dict]) -> None:
        ui = self.ui
        session = get_session()
        logged_in = bool(session and not session.is_guest)
        deleted = bool(route and route["is_deleted"])
        can_edit = bool(route and session and session.can_edit_route(route["user_account_id"]))
        ui.btn_edit.setVisible(can_edit and not deleted)
        ui.btn_delete.setVisible((can_edit and not deleted) or bool(deleted and session and session.is_admin))
        ui.btn_delete.setText("Восстановить" if deleted else "Удалить")
        for button in (ui.btn_export, ui.btn_schedule, ui.btn_leave_review):
            button.setVisible(logged_in and not deleted)

    def loaded(self, data: Optional[dict], error: Optional[Exception]) -> None:
        if error is not None:
            fail(self, error_text(error))
            return
        if not data or data["route"] is None:
            warn(self, "Маршрут не найден или был удалён", "Маршрут недоступен")
            self.close()
            return
        route, points, reviews = data["route"], data["points"], data["reviews"]
        self._route, self._points = route, points
        ui = self.ui
        deleted = bool(route["is_deleted"])
        ui.lbl_route_title.setTextFormat(Qt.TextFormat.PlainText)
        ui.lbl_route_title.setText(route["name"] + (f" ({tr('удалён')})" if deleted else ""))
        ui.lbl_route_props.setText(
            tr_fmt("{type} · {dist} км · {dur} ч · {region}", type=tr(route['route_type']),
                   dist=fmt_num(route['distance_km']), dur=fmt_num(route['duration_h']), region=route['region'])
        )
        self.show_description()
        self.show_points(points)
        self.show_reviews(reviews)
        self.apply_rights(route)
        ui.map_view.set_points(points)
        if not points:
            ui.lbl_weather_desc.setText(tr("Нет точек для запроса погоды"))
            ui.btn_update_weather.setEnabled(False)
        elif not self._external_loaded:
            self._external_loaded = True
            self.load_external(points)

    def load_external(self, points: list[dict]) -> None:
        first = points[0]
        lat, lon = float(first["latitude"]), float(first["longitude"])
        run_async(api.fetch_weather, self.weather_done, lat, lon)
        run_async(api.fetch_overpass_poi, self.poi_done, lat, lon)
        run_async(self.fetch_wiki, self.wiki_done,
                  [first["name"], self._route["name"], first["reserve_name"]], lat, lon)
        run_async(fetch_photo_files, self.photos_done, lat, lon, first["reserve_name"])

    @staticmethod
    def fetch_wiki(names: list[str], lat: float, lon: float) -> dict:
        result: dict = {"extract": ""}
        for name in names:
            for query in api.search_variants(name):
                result = api.fetch_wikimedia_summary(query, lat, lon)
                if result.get("extract") or result.get("source") == "offline":
                    return result
        return result

    def show_description(self) -> None:
        blocks = []
        own = (self._route.get("description") or "") if self._route else ""
        if own:
            blocks.append(own)
        if self._wiki_text:
            title = f" — {self._wiki_title}" if self._wiki_title else ""
            blocks.append(f"Wikimedia{title}\n{self._wiki_text}")
        self.ui.lbl_route_desc.setPlainText("\n\n".join(blocks) or tr("Описание отсутствует"))

    def show_photos(self, photos: list[tuple[dict, bytes]]) -> None:
        lst = self.ui.list_photos
        lst.clear()
        for photo, data in photos:
            pixmap = QPixmap()
            if not pixmap.loadFromData(data):
                continue
            credit = ", ".join(x for x in (photo["author"], photo["license"]) if x)
            item = QListWidgetItem(QIcon(pixmap), f"{photo['title'][:40]}\n{credit[:50]}")
            item.setData(Qt.ItemDataRole.UserRole, photo)
            item.setData(Qt.ItemDataRole.UserRole + 1, pixmap)
            item.setToolTip(tr("Двойной щелчок показывает фото крупнее"))
            lst.addItem(item)
        lst.setVisible(lst.count() > 0)

    def view_photo(self, item: QListWidgetItem) -> None:
        photo = item.data(Qt.ItemDataRole.UserRole)
        lines = [photo["title"]]
        if photo.get("author"):
            lines.append(tr("Автор: {author}").format(author=photo["author"]))
        if photo.get("license"):
            lines.append(tr("Лицензия: {license}").format(license=photo["license"]))
        lines.append(tr("Источник: Wikimedia Commons"))
        box = QMessageBox(self)
        box.setWindowTitle(tr("Фото"))
        box.setIconPixmap(item.data(Qt.ItemDataRole.UserRole + 1))
        box.setText("\n".join(lines))
        box.addButton(tr("Закрыть"), QMessageBox.ButtonRole.AcceptRole)
        box.exec()

    def show_points(self, points: list[dict]) -> None:
        if not points:
            self.ui.lbl_p1_name.setPlainText(tr("У маршрута пока нет точек"))
            return
        self.ui.lbl_p1_name.setPlainText("\n\n".join(
            f"{index}. {p['name']}\n{float(p['latitude']):.4f}, {float(p['longitude']):.4f}"
            f" · {float(p['altitude_m']):g} м · {p['reserve_name']}"
            for index, p in enumerate(points, 1)
        ))

    def show_reviews(self, reviews: list[dict]) -> None:
        ui = self.ui
        if not reviews:
            ui.lbl_stars.setText(tr("Оценок пока нет"))
            ui.lbl_review_text.setPlainText(tr("Отзывов пока нет"))
            return
        average = sum(r["rating"] for r in reviews) / len(reviews)
        ui.lbl_stars.setText(f"{stars(average)} {fmt_num(average)} ({len(reviews)})")
        ui.lbl_review_text.setPlainText("\n\n".join(
            f"{r['author_name']} (@{r['author_login']}) · {fmt_date(r['review_date'])} · {stars(r['rating'])}\n"
            f"{r['review_text']}"
            for r in reviews
        ))

    def weather_done(self, result: Optional[dict], error: Optional[Exception]) -> None:
        ui = self.ui
        ui.btn_update_weather.setEnabled(bool(self._points))
        ui.btn_update_weather.setText(tr("Обновить"))
        result = result or {"temp": None, "error": error_text(error) if error else tr("Нет данных")}
        temp = result.get("temp")
        if temp is None:
            ui.lbl_temp.setText("—")
            ui.lbl_weather_desc.setText(result.get("error") or tr("Нет данных о погоде"))
            ui.lbl_weather_cache.setText(tr("Запрос поставлен в очередь синхронизации"))
            return
        ui.lbl_temp.setText(f"{float(temp):+.0f}°C")
        parts = [str(result.get("description") or "").capitalize()]
        if result.get("wind_speed") is not None:
            parts.append(tr("ветер {speed} м/с").format(speed=fmt_num(result["wind_speed"])))
        if result.get("humidity") is not None:
            parts.append(tr("влажность {humidity} %").format(humidity=result["humidity"]))
        ui.lbl_weather_desc.setText(" · ".join(p for p in parts if p))
        if result.get("_cached"):
            note = tr("Из кеша от {cached_at}").format(cached_at=result.get("_cached_at", "—"))
            if result.get("_error"):
                note = tr("Сервис недоступен. {message}").format(message=note)
            elif result.get("_stale"):
                note += " (данные устарели)"
            ui.lbl_weather_cache.setText(note)
        else:
            ui.lbl_weather_cache.setText(
                tr("OpenWeather · обновлено {time}").format(time=datetime.now().strftime("%H:%M"))
            )

    def poi_done(self, result: Optional[dict], error: Optional[Exception]) -> None:
        if result:
            self.ui.map_view.set_nearby(result.get("elements", []))

    def wiki_done(self, result: Optional[dict], error: Optional[Exception]) -> None:
        if result and result.get("extract"):
            self._wiki_text = result["extract"]
            self._wiki_title = result.get("page_title", "")
            self.show_description()

    def photos_done(self, result: Optional[dict], error: Optional[Exception]) -> None:
        if result and result.get("photos"):
            self.show_photos(result["photos"])

    @guarded
    def update_weather(self) -> None:
        if not self._points:
            return
        first = self._points[0]
        self.ui.btn_update_weather.setEnabled(False)
        self.ui.btn_update_weather.setText(tr("Обновление…"))
        run_async(api.fetch_weather, self.weather_done,
                  float(first["latitude"]), float(first["longitude"]), False)

    @guarded
    def edit_route(self) -> None:
        self.open_child(CreateRouteWindow(self.route_id))

    @guarded
    def delete_or_restore(self) -> None:
        route = self._route
        if not route:
            return
        session = get_session()
        if route["is_deleted"]:
            services.restore_route(session, route)
            info(self, "Маршрут восстановлен")
            self.reload()
            return
        if confirm(
            self,
            tr_fmt("Маршрут «{name}» будет перемещён в корзину и удалён окончательно через {days} дней. Продолжить?",
                   name=route['name'], days=SOFT_DELETE_DAYS),
            "Удаление маршрута",
        ):
            if services.delete_route(session, route):
                info(self, "Маршрут перемещён в корзину")
            else:
                info(self, QUEUED_ROUTE_DELETE_TEXT, "Сохранено на этом компьютере")
            self.close()

    @guarded
    def export_gpx(self) -> None:
        if not self._route:
            return
        if not self._points:
            warn(self, "У маршрута нет точек: экспорт в GPX невозможен", "Экспорт GPX")
            return
        session, route, points = get_session(), self._route, self._points

        def write(path: str) -> None:
            services.export_gpx(session, route, points, with_extension(path, ".gpx"), True, True)

        path = save_file(self, "Сохранить маршрут в GPX", f"{safe_file_name(route['name'])}.gpx",
                         "GPX (*.gpx)", write)
        if path:
            info(self, tr_fmt("Файл сохранён:\n{path}", path=with_extension(path, '.gpx')))

    @guarded
    def schedule_tour(self) -> None:
        self.open_child(CreateTourWindow(preselect_route_id=self.route_id))

    @guarded
    def leave_review(self) -> None:
        session = services.require_user(get_session())
        existing = ReviewRepo.get_user_review(self.route_id, session.user_id)
        if existing and not confirm(
            self, "Вы уже оставили отзыв об этом маршруте. Изменить его?",
            "Отзыв уже есть", yes="Изменить", no="Отмена",
        ):
            return
        self.open_child(AddReviewWindow(self.route_id, self._route["name"], existing))


class CreateRouteWindow(BaseWindow):
    def __init__(self, route_id: Optional[int] = None) -> None:
        super().__init__(Ui_CreateRoute, nested=True)
        self.route_id = route_id
        self._points: list[dict] = []
        self._removed_point_ids: list[int] = []
        self._dirty = False
        ui = self.ui
        ui.lbl_form_title.setText(tr("Редактирование маршрута" if route_id else "Новый маршрут"))
        ui.name_chart.setText(tr("Редактирование маршрута" if route_id else "Создание маршрута"))
        ui.combo_type.addItem("Выберите тип", None)
        for route_type in ROUTE_TYPES:
            ui.combo_type.addItem(route_type, route_type)
        ui.input_region.addItems(REGIONS)
        ui.input_reserve.addItem("Выберите заповедник", None)
        for reserve in ReserveRepo.list_all():
            ui.input_reserve.addItem(reserve["name"], reserve["id"])
        ui.input_lat.setRange(-90, 90)
        ui.input_lat.setDecimals(6)
        ui.input_lon.setRange(-180, 180)
        ui.input_lon.setDecimals(6)
        ui.input_alt.setRange(0, 99999)
        ui.input_alt.setDecimals(1)
        ui.input_length.setRange(0, 999999.99)
        ui.input_length.setDecimals(2)
        ui.input_time.setRange(0, 9999.99)
        ui.input_time.setDecimals(2)
        ui.list_points.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        if route_id is not None:
            self.load_route(route_id)
        self.render_points()
        ui.btn_add_point.clicked.connect(self.add_point)
        ui.btn_update_point.clicked.connect(self.update_point)
        ui.btn_delete_point.clicked.connect(self.delete_point)
        ui.list_points.currentRowChanged.connect(self.on_point_selected)
        ui.btn_save.clicked.connect(self.save)
        bind_shortcut(self, "save", self.save)
        ui.btn_back.clicked.connect(self.request_close)
        ui.btn_cancel.clicked.connect(self.request_close)
        for signal in (
            ui.input_route_name.textChanged, ui.input_region.currentTextChanged,
            ui.input_desc.textChanged, ui.combo_type.currentIndexChanged,
            ui.input_length.valueChanged, ui.input_time.valueChanged,
        ):
            signal.connect(self.mark_dirty)
        self.on_point_selected(-1)
        self._dirty = False

    def mark_dirty(self, *_args: Any) -> None:
        self._dirty = True

    def load_route(self, route_id: int) -> None:
        route = RouteRepo.get(route_id)
        if route is None or route["is_deleted"]:
            raise ServiceError("Маршрут не найден")
        session = get_session()
        if not session or not session.can_edit_route(route["user_account_id"]):
            raise services.PermissionDenied("Изменять маршрут может его автор или администратор")
        ui = self.ui
        ui.input_route_name.setText(route["name"])
        ui.combo_type.setCurrentIndex(max(ui.combo_type.findData(route["route_type"]), 0))
        ui.input_region.setCurrentIndex(max(ui.input_region.findText(route["region"]), 0))
        ui.input_length.setValue(float(route["distance_km"]))
        ui.input_time.setValue(float(route["duration_h"]))
        ui.input_desc.setPlainText(route["description"] or "")
        self._points = [
            {
                "id": p["id"], "name": p["name"], "description": p["description"] or "",
                "latitude": float(p["latitude"]), "longitude": float(p["longitude"]),
                "altitude_m": float(p["altitude_m"]), "reserve_id": p["reserve_id"],
                "reserve_name": p["reserve_name"],
            }
            for p in RouteRepo.get_points(route_id)
        ]

    def point_fields(self) -> dict:
        ui = self.ui
        return {
            "point_name": ui.input_point_name, "point_lat": ui.input_lat,
            "point_lon": ui.input_lon, "point_alt": ui.input_alt,
            "point_reserve": ui.input_reserve,
        }

    def read_point_fields(self) -> dict:
        ui = self.ui
        return {
            "name": ui.input_point_name.text().strip(),
            "latitude": ui.input_lat.value(),
            "longitude": ui.input_lon.value(),
            "altitude_m": ui.input_alt.value(),
            "reserve_id": ui.input_reserve.currentData(),
            "reserve_name": ui.input_reserve.currentText(),
        }

    def render_points(self, select: int = -1) -> None:
        lst = self.ui.list_points
        lst.blockSignals(True)
        lst.clear()
        for number, p in enumerate(self._points, 1):
            lst.addItem(tr_fmt(
                "{number}. {name} — {lat:.6f}, {lon:.6f}, {alt:g} м, {reserve}",
                number=number, name=p['name'], lat=p['latitude'], lon=p['longitude'],
                alt=p['altitude_m'], reserve=p['reserve_name'],
            ))
        lst.blockSignals(False)
        lst.setCurrentRow(select if 0 <= select < len(self._points) else -1)
        self.on_point_selected(lst.currentRow())

    def clear_point_fields(self) -> None:
        ui = self.ui
        ui.input_point_name.clear()
        ui.input_lat.setValue(0)
        ui.input_lon.setValue(0)
        ui.input_alt.setValue(0)
        ui.input_reserve.setCurrentIndex(0)
        show_validation_reset(self.point_fields())

    def on_point_selected(self, row: int) -> None:
        ui = self.ui
        selected = 0 <= row < len(self._points)
        ui.btn_update_point.setEnabled(selected)
        ui.btn_delete_point.setEnabled(selected)
        if not selected:
            return
        point = self._points[row]
        ui.input_point_name.setText(point["name"])
        ui.input_lat.setValue(point["latitude"])
        ui.input_lon.setValue(point["longitude"])
        ui.input_alt.setValue(point["altitude_m"])
        ui.input_reserve.setCurrentIndex(max(ui.input_reserve.findData(point["reserve_id"]), 0))
        show_validation_reset(self.point_fields())

    def validated_point(self) -> Optional[dict]:
        point = self.read_point_fields()
        errors = services.validate_point(point)
        if errors:
            show_validation(self, errors, self.point_fields())
            return None
        show_validation_reset(self.point_fields())
        return point

    @guarded
    def add_point(self) -> None:
        point = self.validated_point()
        if point is None:
            return
        point["description"] = ""
        self._points.append(point)
        self._dirty = True
        self.clear_point_fields()
        self.render_points()

    @guarded
    def update_point(self) -> None:
        row = self.ui.list_points.currentRow()
        if not 0 <= row < len(self._points):
            return
        point = self.validated_point()
        if point is None:
            return
        self._points[row].update(point)
        self._dirty = True
        self.render_points(row)

    @guarded
    def delete_point(self) -> None:
        row = self.ui.list_points.currentRow()
        if not 0 <= row < len(self._points):
            return
        point = self._points[row]
        if not confirm(self, tr_fmt("Удалить точку «{name}» из маршрута?", name=point['name']), "Удаление точки"):
            return
        if point.get("id"):
            self._removed_point_ids.append(point["id"])
        del self._points[row]
        self._dirty = True
        self.clear_point_fields()
        self.render_points()

    def point_fields_unsaved(self) -> bool:
        """Поля точки заполнены, но не применены: введена новая точка или изменена выбранная."""
        current = self.read_point_fields()
        row = self.ui.list_points.currentRow()
        if 0 <= row < len(self._points):
            point = self._points[row]
            return any(point[key] != current[key] for key in ("name", "latitude", "longitude", "altitude_m", "reserve_id"))
        return bool(current["name"])

    @guarded
    def save(self) -> None:
        ui = self.ui
        if self.point_fields_unsaved():
            warn(self, "Данные точки не применены. Нажмите «+ Добавить точку» или «Изменить точку», "
                       "либо очистите поле названия.")
            return
        data = {
            "name": ui.input_route_name.text(),
            "route_type": ui.combo_type.currentData(),
            "region": ui.input_region.currentText(),
            "distance_km": ui.input_length.value(),
            "duration_h": ui.input_time.value(),
            "description": ui.input_desc.toPlainText(),
        }
        fields = {
            "name": ui.input_route_name, "route_type": ui.combo_type, "region": ui.input_region,
            "distance_km": ui.input_length, "duration_h": ui.input_time,
        }
        errors = services.validate_route(data)
        if errors:
            show_validation(self, errors, fields)
            return
        show_validation_reset(fields)
        saved_id = services.save_route(get_session(), self.route_id, data, self._points,
                                       tuple(self._removed_point_ids))
        self._dirty = False
        if saved_id is None:
            info(self, QUEUED_ROUTE_SAVE_TEXT, "Сохранено на этом компьютере")
        else:
            info(self, "Маршрут сохранён")
        self.close()

    def request_close(self) -> None:
        if self._dirty and not confirm(
            self, "Введённые данные не сохранены и будут потеряны. Закрыть форму?",
            "Закрыть без сохранения",
        ):
            return
        self.close()


class AddReviewWindow(BaseWindow):
    def __init__(self, route_id: int, route_name: str, existing: Optional[dict] = None) -> None:
        super().__init__(Ui_AddReview, nested=True)
        self.route_id = route_id
        ui = self.ui
        ui.lbl_modal_title.setText(
            tr("Отзыв о маршруте «{route}»").format(route=route_name)
        )
        ui.input_rating.setCurrentIndex(4)
        if existing:
            ui.input_rating.setCurrentIndex(int(existing["rating"]) - 1)
            ui.input_review.setPlainText(existing["review_text"])
            ui.btn_publish.setText(tr("Сохранить изменения"))
        ui.btn_publish.clicked.connect(self.publish)
        ui.btn_cancel.clicked.connect(self.close)

    @guarded
    def publish(self) -> None:
        ui = self.ui
        text = ui.input_review.toPlainText()
        try:
            changed = services.save_review(
                get_session(), self.route_id, ui.input_rating.currentIndex() + 1, text
            )
        except services.ValidationError as exc:
            mark_invalid(ui.input_review, "text" in exc.errors, exc.errors.get("text", ""))
            warn(self, "\n".join(f"• {m}" for m in exc.errors.values()))
            return
        mark_invalid(ui.input_review, False)
        if changed is None:
            info(self, QUEUED_REVIEW_TEXT, "Сохранено на этом компьютере")
        else:
            info(self, "Отзыв изменён" if changed else "Отзыв опубликован")
        self.close()


class TourListWindow(ListWindow):
    TAB_INDEX = 1
    WATCH_TABLES = ("tour", "route_tour", "tour_status", "user_account")

    def __init__(self) -> None:
        super().__init__(Ui_Tours)
        ui = self.ui
        self._tours: dict[int, dict] = {}
        setup_table(ui.tableWidget, sortable=True)
        ui.btn_open_left.clicked.connect(self.open_card)
        ui.btn_edit_left.clicked.connect(self.edit_tour)
        ui.btn_new_tour.clicked.connect(self.new_tour)
        ui.tableWidget.itemSelectionChanged.connect(self.on_select)
        ui.tableWidget.cellDoubleClicked.connect(lambda *_: self.open_card())
        self._search = SearchDelay(self, ui.searchInput)
        bind_shortcut(self, "find", ui.searchInput.setFocus)
        self.on_select()
        self.reload()

    def reload(self) -> None:
        self.load(TourRepo.list, self.show_tours, self.ui.searchInput.text().strip())

    def show_tours(self, tours: list[dict]) -> None:
        ui = self.ui
        self._tours = {t["id"]: t for t in tours}
        if not tours:
            searching = bool(ui.searchInput.text().strip())
            ui.lblEmptyTitle.setText(tr("Ничего не найдено" if searching else "Туров пока нет"))
            ui.lblEmptySub.setText(
                tr("Измените запрос") if searching
                else tr("Создайте тур кнопкой «+ Новый тур»")
            )
            fill_table(ui.tableWidget, [])
            self.on_select()
            self.set_state(STATE_EMPTY)
            return
        rows = [
            [
                table_item(t["name"], t["name"].casefold(), t["id"]),
                table_item(fmt_date(t["start_date"]), t["start_date"].toordinal()),
                table_item(fmt_date(t["end_date"]), t["end_date"].toordinal()),
                table_item(tr(t["status"])),
            ]
            for t in tours
        ]
        fill_table(ui.tableWidget, rows)
        self.on_select()
        self.set_state(STATE_NORMAL)

    def current_tour(self) -> Optional[dict]:
        tour_id = selected_id(self.ui.tableWidget)
        return self._tours.get(tour_id) if tour_id is not None else None

    def on_select(self) -> None:
        ui = self.ui
        tour = self.current_tour()
        if tour:
            ui.lbl_selected_title.setTextFormat(Qt.TextFormat.PlainText)
            ui.lbl_selected_title.setText(tour["name"])
            ui.lbl_selected_desc.setText(
                tr("Маршрутов: {count} · Организатор: {organizer}").format(
                    count=tour["route_count"], organizer=tour["organizer"]
                )
            )
        else:
            ui.lbl_selected_title.setText(tr("Выбранный тур"))
            ui.lbl_selected_desc.setText(tr("Выберите тур в списке"))
        ui.btn_open_left.setEnabled(tour is not None)
        ui.btn_edit_left.setEnabled(bool(tour and services.can_edit_tour(get_session(), tour)))

    @guarded
    def open_card(self) -> None:
        tour = self.current_tour()
        if tour:
            self.open_child(TourCardWindow(tour["id"]))

    @guarded
    def edit_tour(self) -> None:
        tour = self.current_tour()
        if tour:
            self.open_child(CreateTourWindow(tour_id=tour["id"]))

    @guarded
    def new_tour(self) -> None:
        self.open_child(CreateTourWindow())


class CreateTourWindow(BaseWindow):
    def __init__(self, tour_id: Optional[int] = None, preselect_route_id: Optional[int] = None) -> None:
        super().__init__(Ui_CreateTour, nested=True)
        self.tour_id = tour_id
        ui = self.ui
        ui.lbl_form_title.setText(tr("Редактирование тура" if tour_id else "Планирование тура"))
        ui.name_chart.setText(tr("Редактирование тура" if tour_id else "Планирование тура"))
        ui.listRoutes.clear()
        for edit in (ui.dateStart, ui.dateEnd):
            edit.setCalendarPopup(True)
            edit.setDisplayFormat("MM/dd/yyyy" if current_language() == "en" else "dd.MM.yyyy")
            edit.setDate(QDate.currentDate())
        ui.comboStatus.clear()
        for status in TourRepo.statuses():
            ui.comboStatus.addItem(tr(status["name"]), status["id"])
        if tour_id is None:
            planned_index = ui.comboStatus.findText(tr(services.TOUR_STATUS_PLANNED))
            if planned_index >= 0:
                ui.comboStatus.setCurrentIndex(planned_index)
        selected: set[int] = {preselect_route_id} if preselect_route_id else set()
        routes = RouteRepo.list_for_picker()
        if tour_id is not None:
            tour = TourRepo.get(tour_id)
            if tour is None:
                raise ServiceError("Тур не найден")
            if not services.can_edit_tour(get_session(), tour):
                raise services.PermissionDenied("Изменять тур может его организатор или администратор")
            ui.inputName.setText(tour["name"])
            ui.dateStart.setDate(QDate(tour["start_date"].year, tour["start_date"].month, tour["start_date"].day))
            ui.dateEnd.setDate(QDate(tour["end_date"].year, tour["end_date"].month, tour["end_date"].day))
            ui.comboStatus.setCurrentIndex(max(ui.comboStatus.findData(tour["tour_status_id"]), 0))
            tour_routes = TourRepo.get_routes(tour_id)
            selected = {r["id"] for r in tour_routes}
            known = {r["id"] for r in routes}
            routes += [dict(r, is_deleted=1) for r in tour_routes if r["id"] not in known]
        for route in routes:
            title = f"{route['name']} · {tr(route['route_type'])} · {fmt_num(route['distance_km'])} км"
            if route["is_deleted"]:
                title += f" ({tr('удалён')})"
            item = QListWidgetItem(title)
            item.setFlags(Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsUserCheckable
                          | Qt.ItemFlag.ItemIsSelectable)
            item.setCheckState(
                Qt.CheckState.Checked if route["id"] in selected else Qt.CheckState.Unchecked
            )
            item.setData(Qt.ItemDataRole.UserRole, route["id"])
            ui.listRoutes.addItem(item)
        ui.btn_save.clicked.connect(self.save)
        ui.btn_back.clicked.connect(self.close)
        ui.btn_cancel.clicked.connect(self.close)

    def checked_routes(self) -> list[int]:
        lst = self.ui.listRoutes
        return [
            lst.item(i).data(Qt.ItemDataRole.UserRole)
            for i in range(lst.count())
            if lst.item(i).checkState() == Qt.CheckState.Checked
        ]

    @guarded
    def save(self) -> None:
        ui = self.ui
        fields = {"name": ui.inputName, "end": ui.dateEnd, "status": ui.comboStatus,
                  "routes": ui.listRoutes}
        route_ids = self.checked_routes()
        start, end = ui.dateStart.date().toPython(), ui.dateEnd.date().toPython()
        status_id = ui.comboStatus.currentData()
        errors = services.validate_tour(ui.inputName.text(), start, end, status_id, route_ids)
        if errors:
            show_validation(self, errors, fields)
            return
        show_validation_reset(fields)
        was_new = self.tour_id is None
        saved_id = services.save_tour(get_session(), self.tour_id, ui.inputName.text(), start, end,
                                      status_id, route_ids)
        if saved_id is None:
            info(self, QUEUED_TOUR_TEXT, "Сохранено на этом компьютере")
        else:
            info(self, "Тур запланирован" if was_new else "Тур сохранён")
        self.close()


class TourCardWindow(BaseWindow):
    WATCH_TABLES = ("tour", "route_tour", "route", "tour_status", "user_account")

    def __init__(self, tour_id: int) -> None:
        super().__init__(Ui_TourCard, nested=True)
        self.tour_id = tour_id
        self._tour: Optional[dict] = None
        self._statuses: list[dict] = []
        ui = self.ui
        setup_table(ui.routesTable, stretch=0)
        ui.routesTable.horizontalHeaderItem(4).setText(tr("Регион"))
        ui.btn_back.clicked.connect(self.close)
        ui.btn_change_status.clicked.connect(self.change_status)
        ui.btn_edit.clicked.connect(self.edit_tour)
        ui.btn_cancel_tour.clicked.connect(self.cancel_tour)
        ui.btn_delete_tour.clicked.connect(self.delete_tour)
        ui.routesTable.cellDoubleClicked.connect(self.open_route)
        for button in (ui.btn_change_status, ui.btn_edit, ui.btn_cancel_tour, ui.btn_delete_tour):
            button.setVisible(False)
        self.reload()

    @staticmethod
    def fetch(tour_id: int) -> dict:
        return {
            "tour": TourRepo.get(tour_id),
            "routes": TourRepo.get_routes(tour_id),
            "statuses": TourRepo.statuses(),
        }

    def reload(self) -> None:
        run_async(self.fetch, self.loaded, self.tour_id)

    def refresh(self) -> None:
        self.reload()

    def loaded(self, data: Optional[dict], error: Optional[Exception]) -> None:
        if error is not None:
            fail(self, error_text(error))
            return
        if not data or data["tour"] is None:
            warn(self, "Тур не найден или был удалён", "Тур недоступен")
            self.close()
            return
        ui = self.ui
        tour, routes = data["tour"], data["routes"]
        self._tour, self._statuses = tour, data["statuses"]
        ui.lbl_toolbar_title.setTextFormat(Qt.TextFormat.PlainText)
        ui.lbl_toolbar_title.setText(tour["name"])
        ui.lbl_main_title.setTextFormat(Qt.TextFormat.PlainText)
        ui.lbl_main_title.setText(tour["name"])
        ui.lbl_meta.setText(
            f"{fmt_date(tour['start_date'])} — {fmt_date(tour['end_date'])} · "
            f"{tr('Организатор')}: {tour['organizer']}"
        )
        ui.lbl_status_badge.setText(tr(tour["status"]))
        ui.lbl_stat_start_value.setText(fmt_date(tour["start_date"]))
        ui.lbl_stat_end_value.setText(fmt_date(tour["end_date"]))
        ui.lbl_stat_org_value.setTextFormat(Qt.TextFormat.PlainText)
        ui.lbl_stat_org_value.setText(tour["organizer"])
        ui.lbl_stat_count_value.setText(str(len(routes)))
        distance = sum(float(r["distance_km"]) for r in routes)
        duration = sum(float(r["duration_h"]) for r in routes)
        ui.lbl_desc_text.setText(
            tr(
                "Маршрутов в туре: {count}. Общая протяжённость: {distance} км, "
                "суммарное время в пути: {duration} ч."
            ).format(count=len(routes), distance=fmt_num(distance), duration=fmt_num(duration))
            if routes else tr("В туре нет маршрутов.")
        )
        fill_table(ui.routesTable, [
            [
                table_item(r["name"] + (f" ({tr('удалён')})" if r["is_deleted"] else ""), row_id=r["id"]),
                table_item(tr(r["route_type"])),
                table_item(fmt_num(r["distance_km"]), align=RIGHT),
                table_item(fmt_num(r["duration_h"]), align=RIGHT),
                table_item(r["region"]),
            ]
            for r in routes
        ])
        can_edit = services.can_edit_tour(get_session(), tour)
        cancelled = tour["status"] == services.TOUR_STATUS_CANCELLED
        ui.btn_change_status.setVisible(can_edit)
        ui.btn_edit.setVisible(can_edit)
        ui.btn_cancel_tour.setVisible(can_edit and not cancelled)
        ui.btn_delete_tour.setVisible(can_edit)

    @guarded
    def change_status(self) -> None:
        available = services.available_tour_statuses(self._tour["status"])
        names = [s["name"] for s in self._statuses if s["name"] in available]
        current = names.index(self._tour["status"]) if self._tour["status"] in names else 0
        picked = choose(self, "Статус тура", "Новый статус:", names, current)
        if picked is None or picked == self._tour["status"]:
            return
        status_id = next(s["id"] for s in self._statuses if s["name"] == picked)
        services.change_tour_status(get_session(), self._tour, status_id, picked)
        info(self, "Статус тура изменён")
        self.reload()

    @guarded
    def cancel_tour(self) -> None:
        cancelled = next(
            (s for s in self._statuses if s["name"] == services.TOUR_STATUS_CANCELLED), None
        )
        if cancelled is None:
            raise ServiceError("Статус «Отменён» не найден в справочнике")
        if confirm(self, tr_fmt("Отменить тур «{name}»?", name=self._tour['name']), "Отмена тура",
                   yes="Отменить тур", no="Назад"):
            services.change_tour_status(get_session(), self._tour, cancelled["id"], cancelled["name"])
            info(self, "Тур отменён")
            self.reload()

    @guarded
    def edit_tour(self) -> None:
        self.open_child(CreateTourWindow(tour_id=self.tour_id))

    @guarded
    def delete_tour(self) -> None:
        if not self._tour:
            return
        if confirm(
            self,
            tr_fmt("Удалить тур «{name}»?", name=self._tour['name']),
            "Удаление тура",
            yes="Удалить",
            no="Назад",
        ):
            services.delete_tour(get_session(), self._tour)
            info(self, "Тур удалён")
            self.close()

    @guarded
    def open_route(self, row: int, _column: int) -> None:
        item = self.ui.routesTable.item(row, 0)
        if item is not None:
            self.open_child(RouteCardWindow(item.data(Qt.ItemDataRole.UserRole)))


class ModeBarMixin:
    """Переключение режимов раздела «Импорт и экспорт»."""

    MODE = ""

    def setup_mode_bar(self) -> None:
        ui = self.ui
        buttons = {"import": ui.btn_mode_import, "export": ui.btn_mode_export, "gpx": ui.btn_mode_gpx}
        for key, button in buttons.items():
            button.setChecked(key == self.MODE)
            button.clicked.connect(functools.partial(self.switch_mode, key))

    def switch_mode(self, key: str, _checked: bool = False) -> None:
        if key == self.MODE:
            getattr(self.ui, f"btn_mode_{key}").setChecked(True)
            return
        target = {"import": ImportWindow, "export": ExportWindow, "gpx": GpxExportWindow}[key]
        self.navigate(target)


def with_extension(path: str, extension: str) -> str:
    return path if path.lower().endswith(extension) else path + extension


def safe_file_name(name: str) -> str:
    return re.sub(r'[\\/:*?"<>|]', "_", name).strip() or "export"


class ImportMappingDialog(QDialog):
    def __init__(self, parent: QWidget, dataset: str, preview: dict) -> None:
        super().__init__(parent)
        self.ui = Ui_ImportMappingDialog()
        self.ui.setupUi(self)
        self.dataset = dataset
        self._combos: dict[str, QComboBox] = {}
        self.ui.lblSummary.setText(
            tr("В файле {total} строк. Сопоставьте поля и проверьте первые строки:").format(
                total=preview["total"]
            )
        )
        headers = preview["headers"]
        saved = import_mapping_preferences(dataset)
        for field in services.IMPORT_FIELDS[dataset]:
            combo = QComboBox(self)
            combo.addItem(tr("Не импортировать"), "")
            for header in headers:
                combo.addItem(header, header)
            source = field if field in headers else saved.get(field)
            suggested = next(
                (i for i in range(1, combo.count()) if combo.itemData(i) == source), 0
            )
            combo.setCurrentIndex(suggested)
            self._combos[field] = combo
            required = field in services.IMPORT_REQUIRED[dataset]
            label = services.IMPORT_FIELD_LABELS.get(field, field)
            self.ui.fieldLayout.addRow(label + (" *" if required else ""), combo)

        table = self.ui.previewTable
        table.setRowCount(len(preview["rows"]))
        table.setColumnCount(len(headers))
        table.setHorizontalHeaderLabels(headers)
        for row_index, row in enumerate(preview["rows"]):
            for column_index, header in enumerate(headers):
                value = row.get(header)
                table.setItem(
                    row_index, column_index,
                    QTableWidgetItem("" if value is None else str(value)),
                )
        table.resizeColumnsToContents()
        self.ui.btn_accept.clicked.connect(self.accept)
        self.ui.btn_cancel.clicked.connect(self.reject)

    def mapping(self) -> dict[str, str]:
        return {
            str(combo.currentData()): field
            for field, combo in self._combos.items()
            if combo.currentData()
        }

    def accept(self) -> None:
        missing = [
            services.IMPORT_FIELD_LABELS.get(field, field)
            for field in services.IMPORT_REQUIRED[self.dataset]
            if not self._combos[field].currentData()
        ]
        if missing:
            warn(self, tr_fmt("Нужно сопоставить обязательные поля: {fields}", fields=', '.join(missing)))
            return
        selected_sources = [
            str(combo.currentData()) for combo in self._combos.values() if combo.currentData()
        ]
        if len(selected_sources) != len(set(selected_sources)):
            warn(self, "Каждая колонка файла может быть сопоставлена только одному полю")
            return
        super().accept()


class ImportWindow(ModeBarMixin, BaseWindow):
    TAB_INDEX = 2
    MODE = "import"
    DATASET_KEYS = ["routes", "points", "reserves"]
    EXTENSIONS = {".csv", ".xlsx", ".xlsm", ".json"}

    def __init__(self) -> None:
        super().__init__(Ui_Import)
        self.setMinimumSize(1024, 768)
        ui = self.ui
        self._path: Optional[str] = None
        self._preview: Optional[dict] = None
        self._mapping: Optional[dict[str, str]] = None
        self._mapping_dataset: Optional[str] = None
        self.setup_mode_bar()
        ui.comboType.removeItem(0)
        setup_table(ui.errorTable, stretch=2)
        ui.errorTable.hide()
        set_banner(ui, "success", None)
        set_banner(ui, "error", None)
        ui.btn_import.setEnabled(False)
        self.progress = ui.progressImport
        ui.dropArea.setCursor(Qt.CursorShape.PointingHandCursor)
        ui.dropArea.installEventFilter(self)
        self.setAcceptDrops(True)
        ui.btn_import.clicked.connect(self.import_button_clicked)
        ui.comboType.currentIndexChanged.connect(self.dataset_changed)
        bind_shortcut(self, "import", self.choose_file)

    def eventFilter(self, obj: QObject, event: QEvent) -> bool:
        if obj is self.ui.dropArea and event.type() == QEvent.Type.MouseButtonRelease:
            self.choose_file()
            return True
        return super().eventFilter(obj, event)

    def dragEnterEvent(self, event) -> None:
        urls = event.mimeData().urls()
        if urls and urls[0].isLocalFile():
            event.acceptProposedAction()

    def dropEvent(self, event) -> None:
        urls = event.mimeData().urls()
        if urls and urls[0].isLocalFile():
            self.set_file(urls[0].toLocalFile())

    def choose_file(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self, tr("Выберите файл для импорта"), "",
            tr("Данные (*.csv *.xlsx *.json);;Все файлы (*)")
        )
        if path:
            self.set_file(path)

    def set_file(self, path: str) -> None:
        if Path(path).suffix.lower() not in self.EXTENSIONS:
            warn(self, "Поддерживаются файлы CSV, Excel (.xlsx) и JSON", "Неверный формат файла")
            return
        ui = self.ui
        self._path = path
        self._preview = None
        self._mapping = None
        self._mapping_dataset = None
        ui.lbl_drop_main.setTextFormat(Qt.TextFormat.PlainText)
        ui.lbl_drop_main.setText(Path(path).name)
        ui.lbl_drop_sub.setText(tr("Нажмите, чтобы выбрать другой файл"))
        self.prepare_import()
        set_banner(ui, "success", None)
        set_banner(ui, "error", None)
        ui.errorTable.hide()

    def current_dataset(self) -> str:
        return self.DATASET_KEYS[self.ui.comboType.currentIndex()]

    def dataset_changed(self, *_args: Any) -> None:
        self._preview = None
        self._mapping = None
        self._mapping_dataset = None
        if self._path:
            self.prepare_import()

    def prepare_import(self) -> None:
        if not self._path:
            return
        ui = self.ui
        ui.comboType.setEnabled(False)
        self.progress.show()
        ui.btn_import.setText(tr("Чтение файла…"))
        ui.btn_import.setEnabled(False)
        run_async(
            services.preview_import_file,
            self.preview_ready,
            self._path,
            self.current_dataset(),
        )

    def preview_ready(
        self, preview: Optional[dict], error: Optional[Exception]
    ) -> None:
        ui = self.ui
        ui.comboType.setEnabled(True)
        self.progress.hide()
        if error is not None or preview is None:
            self._preview = None
            self._mapping = None
            self._mapping_dataset = None
            ui.btn_import.setText(tr("Повторить предпросмотр"))
            ui.btn_import.setEnabled(True)
            set_banner(ui, "error", error_text(error) if error else "Не удалось прочитать файл")
            return
        self._preview = preview
        self.open_mapping_dialog()

    def open_mapping_dialog(self) -> None:
        if self._preview is None:
            self.prepare_import()
            return
        dataset = self.current_dataset()
        dialog = ImportMappingDialog(self, dataset, self._preview)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self._mapping = dialog.mapping()
            self._mapping_dataset = dataset
            save_import_mapping_preferences(
                dataset, {target: source for source, target in self._mapping.items()}
            )
            self.ui.btn_import.setText(tr("Импортировать"))
            self.ui.btn_import.setEnabled(True)
            set_banner(
                self.ui, "success",
                tr("Предпросмотр: {total} строк. Сопоставление колонок готово.").format(
                    total=self._preview["total"]
                ),
            )
        else:
            self._mapping = None
            self._mapping_dataset = None
            self.ui.btn_import.setText(tr("Сопоставить колонки"))
            self.ui.btn_import.setEnabled(True)

    def import_button_clicked(self) -> None:
        if not self._path:
            warn(self, "Сначала выберите файл")
            return
        if self._mapping is None or self._mapping_dataset != self.current_dataset():
            if self._preview is None:
                self.prepare_import()
            else:
                self.open_mapping_dialog()
            return
        self.start_import()

    @guarded
    def start_import(self) -> None:
        if not self._path:
            warn(self, "Сначала выберите файл")
            return
        ui = self.ui
        dataset = self.current_dataset()
        ui.btn_import.setEnabled(False)
        ui.btn_import.setText(tr("Импорт…"))
        ui.comboType.setEnabled(False)
        self.progress.show()
        set_banner(ui, "success", None)
        set_banner(ui, "error", None)
        ui.errorTable.hide()
        run_async(
            services.import_data, self.imported, get_session(), self._path, dataset,
            self._mapping,
        )

    def imported(self, result: Optional[services.ImportResult], error: Optional[Exception]) -> None:
        ui = self.ui
        ui.comboType.setEnabled(True)
        self.progress.hide()
        ui.btn_import.setEnabled(True)
        ui.btn_import.setText(tr("Импортировать"))
        if error is not None or result is None:
            set_banner(ui, "error", error_text(error) if error else tr("Не удалось выполнить импорт"))
            return
        if result.ok:
            set_banner(
                ui, "success",
                f"{tr(DATASETS[result.dataset]['title'])}: {result.summary()}",
            )
            return
        line, column, reason = result.errors[0]
        where = (
            tr("Строка {line}, поле «{column}»").format(line=line, column=column)
            if line else tr("Импорт")
        )
        set_banner(
            ui, "error",
            tr("{where}: {reason}. Ошибок: {count}. Данные не импортированы.").format(
                where=where, reason=tr(reason), count=len(result.errors)
            ),
        )
        fill_table(ui.errorTable, [
            [table_item(str(line_no) if line_no else "—"), table_item(tr(column)), table_item(tr(reason))]
            for line_no, column, reason in result.errors
        ])
        ui.errorTable.show()


class ExportWindow(ModeBarMixin, BaseWindow):
    TAB_INDEX = 2
    MODE = "export"
    DATASET_KEYS = ["routes", "points", "reserves"]

    def __init__(self) -> None:
        super().__init__(Ui_Export)
        self.setMinimumSize(1024, 768)
        ui = self.ui
        self._checks = [ui.chkCol1, ui.chkCol2, ui.chkCol3, ui.chkCol4, ui.chkCol5, ui.chkCol6]
        self.progress = ui.progressExport
        self.setup_mode_bar()
        self.selected_only = ui.selectedRoutesOnly
        ui.comboDataset.removeItem(0)
        ui.comboFormat.clear()
        ui.comboFormat.addItems(EXPORT_FORMATS)
        self.csv_encoding = ui.csvEncoding
        self.csv_delimiter = ui.csvDelimiter
        # Значения привязываются к элементам (itemData): текст подписей переводится на английский, значения — нет.
        bind_combo_values(self.csv_encoding, services.CSV_ENCODINGS)
        bind_combo_values(self.csv_delimiter, services.CSV_DELIMITERS)
        self.csv_encoding_label = ui.lbl_csv_encoding
        self.csv_delimiter_label = ui.lbl_csv_delimiter
        self._loading_export_preferences = False
        set_banner(ui, "success", None)
        set_banner(ui, "error", None)
        ui.comboDataset.currentIndexChanged.connect(self.dataset_changed)
        ui.comboFormat.currentIndexChanged.connect(self.format_changed)
        self.selected_only.toggled.connect(self.save_export_template)
        self.csv_encoding.currentIndexChanged.connect(self.save_export_template)
        self.csv_delimiter.currentIndexChanged.connect(self.save_export_template)
        for check in self._checks:
            check.toggled.connect(self.save_export_template)
        ui.btn_browse.clicked.connect(self.browse)
        ui.btn_export.clicked.connect(self.start_export)
        
        # Кнопка генерации отчётов
        if hasattr(ui, 'btn_generate_report'):
            ui.btn_generate_report.clicked.connect(self.generate_report)
        
        bind_shortcut(self, "export", self.start_export)
        self.dataset_changed()

    def dataset_key(self) -> str:
        return self.DATASET_KEYS[self.ui.comboDataset.currentIndex()]

    def dataset_changed(self, *_args: Any) -> None:
        self._loading_export_preferences = True
        columns = DATASETS[self.dataset_key()]["columns"]
        saved = export_template_preferences(self.dataset_key())
        is_routes = self.dataset_key() == "routes"
        self.selected_only.setVisible(is_routes)
        self.selected_only.setChecked(
            bool(saved.get("selected_only", False)) if saved else False
        )
        self.selected_only.setEnabled(bool(LAST_SELECTED_ROUTE_IDS))
        for index, check in enumerate(self._checks):
            check.setVisible(index < len(columns))
            if index < len(columns):
                check.setText(columns[index][1])
                field = columns[index][0]
                check.setChecked(
                    field in saved["columns"] if "columns" in saved else True
                )
        if saved.get("format"):
            self.ui.comboFormat.setCurrentText(saved["format"])
        if saved.get("encoding"):
            self.csv_encoding.setCurrentIndex(max(self.csv_encoding.findData(saved["encoding"]), 0))
        if saved.get("delimiter"):
            self.csv_delimiter.setCurrentIndex(max(self.csv_delimiter.findData(saved["delimiter"]), 0))
        self._loading_export_preferences = False
        self.format_changed()
        self.save_export_template()

    def format_changed(self, *_args: Any) -> None:
        is_csv = self.ui.comboFormat.currentText() == "CSV"
        for widget in (
            self.csv_encoding_label, self.csv_encoding,
            self.csv_delimiter_label, self.csv_delimiter,
        ):
            widget.setVisible(is_csv)
        path = self.ui.inputPath.text().strip()
        if path:
            self.ui.inputPath.setText(self.with_extension(path))
        self.save_export_template()

    def save_export_template(self, *_args: Any) -> None:
        if self._loading_export_preferences:
            return
        key = self.dataset_key()
        columns = [
            field
            for (field, _label), check in zip(DATASETS[key]["columns"], self._checks)
            if check.isChecked()
        ]
        if not columns:
            return
        save_export_template_preferences(
            key,
            {
                "format": self.ui.comboFormat.currentText(),
                "columns": columns,
                "encoding": self.csv_encoding.currentData(),
                "delimiter": self.csv_delimiter.currentData(),
                "selected_only": self.selected_only.isChecked(),
            },
        )

    def with_extension(self, path: str) -> str:
        extension = FORMAT_EXTENSIONS[self.ui.comboFormat.currentText()]
        target = Path(path)
        if target.suffix.lower() in set(FORMAT_EXTENSIONS.values()):
            return str(target.with_suffix(extension))
        return path + extension

    def browse(self) -> None:
        fmt = self.ui.comboFormat.currentText()
        key = self.dataset_key()
        extension = FORMAT_EXTENSIONS[fmt]
        path, _ = QFileDialog.getSaveFileName(
            self, tr("Сохранить файл"), f"export_{key}{extension}", f"{fmt} (*{extension})"
        )
        if path:
            self.ui.inputPath.setText(self.with_extension(path))

    @guarded
    def generate_report(self) -> None:
        """Сгенерировать отчёт."""
        from PySide6.QtWidgets import QFileDialog
        from datetime import datetime
        
        session = get_session()
        if not session:
            fail(self, "Необходимо авторизоваться")
            return
        
        # Маппинг типов отчётов
        report_types = {
            0: 'statistical',
            1: 'detailed_routes',
            2: 'detailed_tours'
        }
        
        report_type = report_types[self.ui.cmb_report_type.currentIndex()]
        format_type = self.ui.cmb_report_format.currentText()
        
        # Автоматическое имя файла
        ext = ".pdf" if "PDF" in format_type else ".xlsx"
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        default_name = f"{report_type}_{timestamp}{ext}"
        
        # Сразу открываем диалог сохранения с заполненным именем
        path, _ = QFileDialog.getSaveFileName(
            self, "Сохранить отчёт", default_name, f"Отчёт (*{ext})"
        )
        if not path:
            return
        
        try:
            self.ui.btn_generate_report.setEnabled(False)
            self.ui.btn_generate_report.setText("Генерация...")
            
            if "Excel" in format_type:
                services.export_data(
                    session,
                    'routes' if 'routes' in report_type else 'tours',
                    ['name', 'route_type', 'distance_km', 'duration_h', 'region', 'rating'],
                    'Excel',
                    path
                )
            else:
                services.generate_full_report(session, report_type, path)
            
            info(self, tr_fmt("Отчёт успешно сгенерирован:\n{path}", path=path), "Готово")
            
        except Exception as e:
            fail(self, tr_fmt("Ошибка генерации отчёта:\n{error}", error=e), "Ошибка")
        finally:
            self.ui.btn_generate_report.setEnabled(True)
            self.ui.btn_generate_report.setText("Сгенерировать отчёт")

    @guarded
    def start_export(self) -> None:
        ui = self.ui
        set_banner(ui, "success", None)
        set_banner(ui, "error", None)
        raw = ui.inputPath.text().strip()
        mark_invalid(ui.inputPath, not raw, "Укажите путь к файлу")
        if not raw:
            warn(self, "Укажите путь к файлу или нажмите «Обзор…»")
            return
        path = self.with_extension(raw)
        if not Path(path).parent.is_dir():
            mark_invalid(ui.inputPath, True, "Папка не существует")
            warn(self, "Указанная папка не существует. Выберите другое место.")
            return
        if Path(path).exists() and not confirm(
            self, tr_fmt("Файл «{name}» уже существует. Заменить его?", name=Path(path).name), "Файл существует",
            yes="Заменить", no="Отмена",
        ):
            return
        mark_invalid(ui.inputPath, False)
        key = self.dataset_key()
        spec = DATASETS[key]["columns"]
        columns = [name for (name, _t), check in zip(spec, self._checks) if check.isChecked()]
        if not columns:
            warn(self, "Выберите хотя бы одну колонку")
            return
        selected_ids = None
        if key == "routes" and self.selected_only.isChecked():
            selected_ids = list(LAST_SELECTED_ROUTE_IDS)
            if not selected_ids:
                warn(self, "В каталоге выберите один или несколько маршрутов")
                return
        ui.btn_export.setEnabled(False)
        self.progress.show()
        filters = dict(LAST_ROUTE_FILTERS) if key == "routes" else None
        run_async(services.export_data, self.exported, get_session(), key, columns,
                  ui.comboFormat.currentText(), path, filters,
                  self.csv_delimiter.currentData(),
                  self.csv_encoding.currentData(),
                  selected_ids)

    def exported(self, written: Optional[list], error: Optional[Exception]) -> None:
        self.progress.hide()
        self.ui.btn_export.setEnabled(True)
        if error is not None:
            set_banner(self.ui, "error", error_text(error))
            if isinstance(error, services.FileAccessError) and confirm(
                self, tr_fmt("{error}.\nВыбрать другое место для сохранения?", error=error), "Не удалось сохранить файл",
                yes="Выбрать", no="Отмена",
            ):
                self.browse()
                self.start_export()
            return
        names = ", ".join(Path(p).name for p in written)
        set_banner(self.ui, "success", tr_fmt("Файл сохранён: {names}", names=names))


class GpxExportWindow(ModeBarMixin, BaseWindow):
    TAB_INDEX = 2
    MODE = "gpx"

    def __init__(self) -> None:
        super().__init__(Ui_Gpx)
        ui = self.ui
        self._points: list[dict] = []
        self._routes: dict[int, dict] = {}
        self.setup_mode_bar()
        ui.chkWaypoints.setChecked(True)
        ui.chkElevations.setChecked(True)
        set_banner(ui, "success", None)
        set_banner(ui, "error", None)
        ui.lbl_error_hint.hide()
        routes = RouteRepo.list_brief()
        self._routes = {r["id"]: r for r in routes}
        ui.comboRoute.clear()
        for route in routes:
            ui.comboRoute.addItem(route["name"], route["id"])
        ui.comboRoute.currentIndexChanged.connect(self.route_changed)
        ui.btn_browse.clicked.connect(self.browse)
        ui.btn_export.clicked.connect(self.start_export)
        ui.btn_cancel.clicked.connect(self.cancel)
        self.route_changed()

    def route_changed(self, *_args: Any) -> None:
        ui = self.ui
        route_id = ui.comboRoute.currentData()
        set_banner(ui, "success", None)
        set_banner(ui, "error", None)
        if route_id is None:
            self._points = []
            ui.lbl_error_hint.setText(tr("Нет маршрутов для экспорта"))
            ui.lbl_error_hint.show()
            ui.btn_export.setEnabled(False)
            return
        self._points = RouteRepo.get_points(route_id)
        ui.lbl_error_hint.setText(tr("Без точек маршрута экспорт невозможен"))
        ui.lbl_error_hint.setVisible(not self._points)
        ui.btn_export.setEnabled(bool(self._points))

    def browse(self) -> None:
        name = safe_file_name(self.ui.comboRoute.currentText())
        path, _ = QFileDialog.getSaveFileName(self, tr("Сохранить GPX"), f"{name}.gpx", "GPX (*.gpx)")
        if path:
            self.ui.inputPath.setText(path if path.lower().endswith(".gpx") else path + ".gpx")

    def cancel(self) -> None:
        self.navigate(ImportWindow)

    @guarded
    def start_export(self) -> None:
        ui = self.ui
        set_banner(ui, "success", None)
        set_banner(ui, "error", None)
        raw = ui.inputPath.text().strip()
        mark_invalid(ui.inputPath, not raw, "Укажите путь к файлу")
        if not raw:
            warn(self, "Укажите путь к файлу или нажмите «Обзор…»")
            return
        path = raw if raw.lower().endswith(".gpx") else raw + ".gpx"
        if Path(path).exists() and not confirm(
            self, tr_fmt("Файл «{name}» уже существует. Заменить его?", name=Path(path).name), "Файл существует",
            yes="Заменить", no="Отмена",
        ):
            return
        route_id = ui.comboRoute.currentData()
        if route_id not in self._routes:
            return
        route = RouteRepo.get(route_id)
        if route is None:
            return
        ui.btn_export.setEnabled(False)
        run_async(services.export_gpx, self.exported, get_session(), route, self._points, path,
                  ui.chkWaypoints.isChecked(), ui.chkElevations.isChecked())

    def exported(self, _result: Any, error: Optional[Exception]) -> None:
        ui = self.ui
        ui.btn_export.setEnabled(bool(self._points))
        if error is None:
            set_banner(ui, "success", "Файл сохранён")
            return
        set_banner(ui, "error", error_text(error))
        if isinstance(error, services.FileAccessError) and confirm(
            self, tr_fmt("{error}.\nВыбрать другое место для сохранения?", error=error), "Не удалось сохранить файл",
            yes="Выбрать", no="Отмена",
        ):
            self.browse()
            if ui.inputPath.text().strip():
                self.start_export()


SERVICE_BY_CHECK = (
    ("chkGeodata", "Overpass"),
    ("chkWeather", "OpenWeather"),
    ("chkDescriptions", "Wikimedia"),
)


class SyncWindow(ListWindow):
    TAB_INDEX = 3
    WATCH_TABLES = ()

    def watch_fingerprint(self) -> str:
        return api.queue_fingerprint()

    def __init__(self) -> None:
        services.require_user(get_session())
        super().__init__(Ui_Sync)
        ui = self.ui
        self._status_template = "Готово к синхронизации" if api.is_online() else "Нет соединения"
        self._status_values: dict[str, Any] = {}
        for check, _service in SERVICE_BY_CHECK:
            getattr(ui, check).setChecked(True)
        setup_table(ui.tableQueue, stretch=1)
        ui.btn_sync.clicked.connect(self.start_sync)
        bind_shortcut(self, "sync", self.start_sync)
        self.show_status()
        self.reload()

    def apply_network(self, online: bool) -> None:
        super().apply_network(online)
        if hasattr(self, "_status_template"):
            self._status_template = "Готово к синхронизации" if online else "Нет соединения"
            self._status_values = {}
            self.show_status()

    def show_status(self) -> None:
        last = api.get_setting("last_sync_success", "—")
        if last != "—":
            try:
                last = fmt_datetime(datetime.strptime(last, api.DISPLAY_FORMAT))
            except (TypeError, ValueError):
                pass
        status = tr(self._status_template).format(**self._status_values)
        self.ui.lbl_status.setText(
            tr("Статус: {status}\nПоследняя успешная синхронизация: {last}").format(
                status=status, last=last
            )
        )

    def reload(self) -> None:
        self.load(api.queue_list, self.show_queue)

    def show_queue(self, items: list[dict]) -> None:
        if not items:
            self.ui.lblEmptyTitle.setText(tr("Очередь пуста"))
            self.ui.lblEmptySub.setText(tr("Нет запросов, ожидающих выполнения"))
            fill_table(self.ui.tableQueue, [])
            self.set_state(STATE_EMPTY)
            return
        rows = []
        for item in items:
            status = tr(item["status"])
            if item["last_error"]:
                status += f" ({item['last_error']})"
            rows.append([
                table_item(item["service"], row_id=item["id"]),
                table_item(api.queue_describe(item)),
                table_item(status),
            ])
        fill_table(self.ui.tableQueue, rows)
        self.set_state(STATE_NORMAL)

    @guarded
    def start_sync(self) -> None:
        selected = {name for check, name in SERVICE_BY_CHECK if getattr(self.ui, check).isChecked()}
        if not selected:
            warn(self, "Выберите типы данных для синхронизации")
            return
        self.ui.btn_sync.setEnabled(False)
        self._status_template = "Выполняется синхронизация…"
        self._status_values = {}
        self.show_status()
        run_async(self.run_sync, self.sync_done, selected)

    @staticmethod
    def run_sync(selected: set) -> Optional[list]:
        if not api.probe_online():
            return None
        return api.process_queue(selected)

    def sync_done(self, results: Optional[list], error: Optional[Exception]) -> None:
        self.ui.btn_sync.setEnabled(True)
        if error is not None:
            self._status_template = error_text(error)
            self._status_values = {}
        elif results is None:
            self._status_template = "Нет соединения — запросы остаются в очереди"
            self._status_values = {}
        elif not results:
            self._status_template = "Нет запросов для выбранных типов данных"
            self._status_values = {}
        else:
            done = sum(1 for r in results if r["status"] == api.STATUS_DONE)
            self._status_template = "Выполнено {done} из {total}"
            self._status_values = {"done": done, "total": len(results)}
        self.show_status()
        self.reload()


class UsersWindow(ListWindow):
    TAB_INDEX = 4
    WATCH_TABLES = ("user_account", "audit_log")

    def __init__(self) -> None:
        services.require_admin(get_session())
        super().__init__(Ui_Users)
        ui = self.ui
        self._users: dict[int, dict] = {}
        setup_table(ui.userTable, sortable=True, stretch=1)
        ui.btn_change_role.clicked.connect(self.change_role)
        ui.btn_block.clicked.connect(self.toggle_block)
        self._delete_button = QPushButton(tr("Удалить"))
        self._delete_button.setObjectName("btn_block")
        self._delete_button.setToolTip(tr("Удаляет учётную запись, если нет связанных маршрутов, туров и отзывов"))
        self._delete_button.clicked.connect(self.delete_user)
        _users_row = ui.btn_block.parentWidget().layout()
        if isinstance(_users_row, QBoxLayout):
            _users_row.insertWidget(_users_row.indexOf(ui.btn_block) + 1, self._delete_button)
        else:
            _users_row.addWidget(self._delete_button)
        ui.btn_change_name.clicked.connect(self.change_name)
        ui.btn_reset_password.clicked.connect(self.reset_password)
        ui.btn_reset_totp.clicked.connect(self.reset_totp)
        ui.userTable.itemSelectionChanged.connect(self.on_select)
        self._search = SearchDelay(self, ui.searchInput)
        self.on_select()
        self.reload()

    def reload(self) -> None:
        self.load(UserRepo.list_all, self.show_users)

    def show_users(self, users: list[dict]) -> None:
        ui = self.ui
        query = ui.searchInput.text().strip().casefold()
        if query:
            users = [u for u in users if query in u["login"].casefold() or query in u["name"].casefold()]
        self._users = {u["id"]: u for u in users}
        if not users:
            ui.lblEmptyTitle.setText(tr("Ничего не найдено"))
            ui.lblEmptySub.setText(tr("Измените запрос"))
            fill_table(ui.userTable, [])
            self.on_select()
            self.set_state(STATE_EMPTY)
            return
        fill_table(ui.userTable, [
            [
                table_item(u["login"], row_id=u["id"]),
                table_item(u["name"]),
                    table_item(tr(u["role"])),
                    table_item(tr("Заблокирован" if u["is_blocked"] else "Активен")),
                table_item(
                    fmt_datetime(u["last_login"]),
                    u["last_login"].timestamp() if u["last_login"] else 0,
                ),
            ]
            for u in users
        ])
        self.on_select()
        self.set_state(STATE_NORMAL)

    def current_user(self) -> Optional[dict]:
        user_id = selected_id(self.ui.userTable)
        return self._users.get(user_id) if user_id is not None else None

    def on_select(self) -> None:
        ui = self.ui
        user = self.current_user()
        if user:
            ui.lbl_selected_title.setTextFormat(Qt.TextFormat.PlainText)
            ui.lbl_selected_title.setText(user["login"])
            status = tr("Заблокирован" if user["is_blocked"] else "Активен")
            two_factor = tr("Включена" if user["totp_enabled"] else "Не подключена")
            ui.lbl_selected_desc.setText(
                f"{tr('Роль')}: {tr(user['role'])} · {tr('Статус')}: {status} · 2FA: {two_factor}"
            )
            ui.btn_block.setText(tr("Разблокировать" if user["is_blocked"] else "Заблокировать"))
        else:
            ui.lbl_selected_title.setText(tr("Выбранный пользователь"))
            ui.lbl_selected_desc.setText(tr("Выберите пользователя в списке"))
            ui.btn_block.setText(tr("Заблокировать"))
        ui.btn_change_role.setEnabled(user is not None)
        ui.btn_block.setEnabled(user is not None)
        ui.btn_change_name.setEnabled(user is not None)
        ui.btn_reset_password.setEnabled(user is not None)
        ui.btn_reset_totp.setEnabled(user is not None and bool(user.get("totp_enabled")))

    @guarded
    def change_role(self) -> None:
        user = self.current_user()
        if not user:
            return
        roles = [ROLE_USER, ROLE_ADMIN]
        picked = choose(self, "Изменение роли", f"Роль пользователя {user['login']}:",
                        roles, roles.index(user["role"]) if user["role"] in roles else 0)
        if picked is None or picked == user["role"]:
            return
        services.change_user_role(get_session(), user, picked)
        info(self, "Роль изменена")
        self.reload()

    @guarded
    def delete_user(self) -> None:
        user = self.current_user()
        if not user:
            return
        question = tr("Удалить учётную запись {login} без возможности восстановления?").format(login=user["login"])
        if not confirm(self, question, "Удаление пользователя"):
            return
        services.delete_user(get_session(), user)
        info(self, "Учётная запись удалена")
        self.reload()

    def toggle_block(self) -> None:
        user = self.current_user()
        if not user:
            return
        block = not user["is_blocked"]
        question = (
            f"Заблокировать пользователя {user['login']}? Он не сможет войти в систему."
            if block else f"Разблокировать пользователя {user['login']}?"
        )
        if confirm(self, question, "Блокировка пользователя"):
            services.set_user_blocked(get_session(), user, block)
            info(self, "Пользователь заблокирован" if block else "Пользователь разблокирован")
            self.reload()

    @guarded
    def reset_password(self) -> None:
        user = self.current_user()
        if not user:
            return
        password, accepted = QInputDialog.getText(
            self, tr("Сброс пароля"),
            tr("Новый пароль для {login}:").format(login=user["login"]),
            QLineEdit.EchoMode.Password,
        )
        if not accepted:
            return
        confirmation, accepted = QInputDialog.getText(
            self, tr("Подтверждение пароля"), tr("Повторите новый пароль:"),
            QLineEdit.EchoMode.Password,
        )
        if not accepted:
            return
        if password != confirmation:
            warn(self, "Пароли не совпадают")
            return
        services.reset_user_password(get_session(), user, password)
        info(self, "Пароль пользователя изменён")

    @guarded
    def reset_totp(self) -> None:
        user = self.current_user()
        if not user or not user.get("totp_enabled"):
            return
        question = tr(
            "Сбросить двухфакторную защиту для пользователя {login}? "
            "При следующем входе ему потребуется настроить её заново."
        ).format(login=user["login"])
        if confirm(self, question, "Сброс 2FA"):
            services.reset_user_totp(get_session(), user)
            info(self, "Двухфакторная защита сброшена")
            self.reload()

    @guarded
    def change_name(self) -> None:
        user = self.current_user()
        if not user:
            return
        name, accepted = QInputDialog.getText(
            self, tr("Изменить имя"),
            tr("Новое имя для {login}:").format(login=user["login"]),
            QLineEdit.EchoMode.Normal, user["name"],
        )
        if not accepted:
            return
        services.change_user_name(get_session(), user, name)
        info(self, "Имя пользователя изменено")
        self.reload()


class AuditWindow(ListWindow):
    TAB_INDEX = 5
    WATCH_TABLES = ("audit_log", "user_account")

    def __init__(self) -> None:
        services.require_admin(get_session())
        super().__init__(Ui_Audit)
        ui = self.ui
        self._rows: list[dict] = []
        self._filters_loaded = False
        setup_table(ui.auditTable, stretch=5)
        today = QDate.currentDate()
        for edit, value in ((ui.dateFrom, today.addDays(-180)), (ui.dateTo, today)):
            edit.setCalendarPopup(True)
            edit.setDisplayFormat("MM/dd/yyyy" if current_language() == "en" else "dd.MM.yyyy")
            edit.setDate(value)
        ui.btn_apply.clicked.connect(self.reload)
        ui.btn_export.clicked.connect(self.export_rows)
        self.reload()

    def filters(self) -> dict:
        ui = self.ui
        return {
            "date_from": ui.dateFrom.date().toPython(),
            "date_to": ui.dateTo.date().toPython(),
            "user_login": ui.comboUser.currentText() if ui.comboUser.currentIndex() > 0 else None,
            "action": ui.comboAction.currentText() if ui.comboAction.currentIndex() > 0 else None,
        }

    @staticmethod
    def fetch(filters: dict, with_lists: bool) -> dict:
        return {
            "rows": AuditRepo.search(**filters),
            "users": AuditRepo.user_logins() if with_lists else None,
            "actions": AuditRepo.actions() if with_lists else None,
        }

    def reload(self) -> None:
        filters = self.filters()
        if filters["date_from"] > filters["date_to"]:
            warn(self, "Дата «с» не может быть позже даты «по»")
            return
        self.load(self.fetch, self.show_rows, filters, not self._filters_loaded)

    def show_rows(self, data: dict) -> None:
        ui = self.ui
        if data["users"] is not None:
            for combo, values in ((ui.comboUser, data["users"]), (ui.comboAction, data["actions"])):
                combo.blockSignals(True)
                combo.addItems(values)
                combo.blockSignals(False)
            self._filters_loaded = True
        rows = data["rows"]
        self._rows = rows
        if not rows:
            ui.lblEmptyTitle.setText(tr("Записей не найдено"))
            ui.lblEmptySub.setText(tr("Измените период или фильтры"))
            fill_table(ui.auditTable, [])
            self.set_state(STATE_EMPTY)
            return
        table_rows = []
        for r in rows:
            result = table_item(r["result"])
            if r["result"] != "Успех":
                result.setForeground(Qt.GlobalColor.red)
            details = table_item(r["details"] or "")
            details.setToolTip(r["details"] or "")
            table_rows.append([
                table_item(fmt_datetime(r["created_at"])),
                table_item(r["user_login"] or "—"),
                table_item(r["action"]),
                table_item(r["object"] or ""),
                result,
                details,
            ])
        fill_table(ui.auditTable, table_rows)
        self.set_state(STATE_NORMAL)

    @guarded
    def export_rows(self) -> None:
        if not self._rows:
            warn(self, "Нет записей для экспорта", "Экспорт журнала")
            return
        session, rows = get_session(), self._rows
        path = save_file(self, "Сохранить журнал аудита", "audit_log.csv", "CSV (*.csv)",
                         lambda p: services.export_audit(session, rows, with_extension(p, ".csv")))
        if path:
            info(self, tr_fmt("Записей сохранено: {count}", count=len(rows)))


class ReportWindow(QMainWindow):
    """Окно генерации отчётов (PDF/Excel)."""
    
    def __init__(self) -> None:
        super().__init__()
        self.ui = Ui_ReportWindow()
        self.ui.setupUi(self)
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose, True)
        self.ui.btn_generate.clicked.connect(self.generate_report)
        self.ui.btn_cancel.clicked.connect(self.close)
    
    @guarded
    def generate_report(self):
        """Генерация отчёта."""
        from PySide6.QtWidgets import QFileDialog
        
        session = get_session()
        if not session:
            fail(self, "Необходимо авторизоваться")
            return
        
        # Маппинг типов отчётов
        report_types = {
            0: 'statistical',
            1: 'detailed_routes',
            2: 'detailed_tours'
        }
        
        report_type = report_types[self.ui.cmb_report_type.currentIndex()]
        format_type = self.ui.cmb_format.currentText()
        
        # Диалог сохранения
        ext = "PDF files (*.pdf)" if format_type == "PDF" else "Excel files (*.xlsx)"
        path, _ = QFileDialog.getSaveFileName(
            self, "Сохранить отчёт", "", ext
        )
        
        if not path:
            return
        
        try:
            self.ui.btn_generate.setEnabled(False)
            self.ui.btn_generate.setText("Генерация...")
            
            # Для Excel используем экспорт данных
            if format_type == "Excel":
                services.export_data(
                    session, 
                    'routes' if 'routes' in report_type else 'tours',
                    ['name', 'route_type', 'distance_km', 'duration_h', 'region', 'rating'],
                    'Excel',
                    path
                )
            else:
                # Для PDF используем reports.py
                services.generate_full_report(session, report_type, path)
            
            info(self, tr_fmt("Отчёт успешно сгенерирован:\n{path}", path=path), "Готово")
            self.close()
            
        except Exception as e:
            fail(self, tr_fmt("Ошибка генерации отчёта:\n{error}", error=e), "Ошибка")
        finally:
            self.ui.btn_generate.setEnabled(True)
            self.ui.btn_generate.setText("Сгенерировать")


class SettingsWindow(BaseWindow):
    TAB_INDEX = 6

    def __init__(self) -> None:
        services.require_admin(get_session())
        super().__init__(Ui_Settings)
        self.setMinimumSize(1024, 768)
        ui = self.ui
        ui.input_api_key.setEchoMode(QLineEdit.EchoMode.Password)
        ui.input_ttl.setRange(60, 30 * 24 * 3600)
        ui.input_ttl.setSuffix(tr(" с"))
        ui.input_timeout.setRange(1, 60)
        ui.input_timeout.setSuffix(" с")
        self.retry_input = ui.input_retries
        self.retry_input.setRange(0, api.MAX_RETRY_COUNT)
        ui.input_api_key.setText(api.get_openweather_key())
        ui.input_osm.setText(api.get_overpass_url())
        ui.input_ttl.setValue(api.get_cache_ttl())
        ui.input_timeout.setValue(api.get_timeout())
        self.retry_input.setValue(api.get_retry_count())
        ui.btn_save_cache.clicked.connect(self.save_cache)
        ui.btn_clear_cache.clicked.connect(self.clear_cache)
        ui.btn_save_api.clicked.connect(self.save_api)
        ui.btn_check_conn.clicked.connect(self.check_connection)
        self.log_button = ui.btn_app_log
        self.log_button.clicked.connect(self.open_log)
        self.shortcuts_button = ui.btn_app_shortcuts
        self.shortcuts_button.clicked.connect(self.open_shortcuts)
        self.stats_button = ui.btn_app_stats
        self.stats_button.clicked.connect(self.open_stats)
        
        # Кнопка бэкапа
        self.backup_button = QPushButton(tr("Создать бэкап"))
        self.backup_button.clicked.connect(self.open_backup_settings)
        self.db_button = QPushButton(tr("Подключение к базе данных…"))
        self.db_button.clicked.connect(self.open_db_connection)
        if hasattr(ui, 'btn_app_stats') and ui.btn_app_stats.parent():
            layout = ui.btn_app_stats.parent().layout()
            if layout:
                layout.addWidget(self.backup_button)
                layout.addWidget(self.db_button)
        self._add_bot_token_block()
        
        bind_shortcut(self, "cache", self.clear_cache)
        self.show_stats()

    def open_log(self) -> None:
        LogViewerDialog(self).exec()

    def open_shortcuts(self) -> None:
        ShortcutSettingsDialog(self).exec()

    def open_stats(self) -> None:
        AdminStatsDialog(self).exec()

    def open_backup_settings(self) -> None:
        from backup_dialog import BackupSettingsDialog
        BackupSettingsDialog(self).exec()

    def open_db_connection(self) -> None:
        if DbConnectionDialog(self).exec() == QDialog.DialogCode.Accepted:
            services.log_settings_change(get_session(), "Подключение к базе данных изменено")

    def _add_bot_token_block(self) -> None:
        """Поле токена бота: значение хранится зашифрованно (secrets_store), в интерфейсе показывается только хвост."""
        from PySide6.QtWidgets import QHBoxLayout, QLabel, QLineEdit, QPushButton, QVBoxLayout, QWidget

        block = QVBoxLayout()
        title = QLabel(tr("Токен бота"))
        row = QHBoxLayout()
        self.bot_token_edit = QLineEdit()
        self.bot_token_edit.setEchoMode(QLineEdit.EchoMode.Password)
        self.bot_token_edit.setPlaceholderText(tr("Вставьте токен; пустое поле и «Сохранить» удаляют токен"))
        self.bot_token_hint = QLabel()
        save = QPushButton(tr("Сохранить токен"))
        save.clicked.connect(self.save_bot_token)
        row.addWidget(self.bot_token_edit, 1)
        row.addWidget(save)
        block.addWidget(title)
        block.addLayout(row)
        block.addWidget(self.bot_token_hint)
        self._refresh_bot_token_hint()
        host = QWidget()
        host.setLayout(block)
        right = self.ui.rightLayout
        right.insertWidget(max(0, right.count() - 1), host)

    def _refresh_bot_token_hint(self) -> None:
        hint = secrets_store.secret_hint(secrets_store.BOT_TOKEN)
        self.bot_token_hint.setText(tr("Сохранён: {hint}").format(hint=hint) if hint
                                    else tr("Токен не сохранён"))

    @guarded
    def save_bot_token(self) -> None:
        token = self.bot_token_edit.text().strip()
        secrets_store.set_secret(secrets_store.BOT_TOKEN, token)
        self.bot_token_edit.clear()
        services.log_settings_change(get_session(), "Токен бота: " + ("сохранён" if token else "удалён"))
        self._refresh_bot_token_hint()
        info(self, tr("Токен бота сохранён.") if token else tr("Токен бота удалён."))

    def show_stats(self) -> None:
        stats = api.cache_stats()
        self.ui.statsValue.setText(
            tr("Записей: {total} (актуальных: {valid}) · Фото: {photos} · Размер: {size} КБ").format(
                total=stats["total"], valid=stats["valid"], photos=stats["photos"],
                size=f"{stats['size_bytes'] / 1024:.1f}",
            )
        )

    @guarded
    def save_cache(self) -> None:
        api.set_cache_ttl(self.ui.input_ttl.value())
        services.log_settings_change(get_session(), f"TTL кеша: {self.ui.input_ttl.value()} с")
        info(self, "Время жизни кеша сохранено")

    @guarded
    def clear_cache(self) -> None:
        options = ["Весь кеш", *api.SERVICES]
        selected = choose(self, "Очистка кеша", "Что очистить?", options)
        if selected is None:
            return
        service = None if selected == "Весь кеш" else selected
        scope = tr("полностью") if service is None else tr("сервиса {service}").format(service=service)
        if not confirm(self, tr("Удалить кеш {scope}?").format(scope=scope), "Очистка кеша"):
            return
        removed = api.cache_clear(service)
        services.log_settings_change(
            get_session(), f"Очистка кеша ({scope}): {removed} записей"
        )
        self.show_stats()

    @guarded
    def save_api(self) -> None:
        ui = self.ui
        url = ui.input_osm.text().strip()
        valid = bool(re.match(r"^https?://\S+$", url))
        mark_invalid(ui.input_osm, not valid, "Введите адрес вида https://...")
        if not valid:
            warn(self, "Адрес Overpass должен начинаться с http:// или https://")
            return
        api.set_openweather_key(ui.input_api_key.text().strip())
        api.set_overpass_url(url)
        api.set_timeout(ui.input_timeout.value())
        api.set_retry_count(self.retry_input.value())
        services.log_settings_change(get_session(), "Параметры API")
        info(self, "Параметры API сохранены")

    @guarded
    def check_connection(self) -> None:
        ui = self.ui
        ui.btn_check_conn.setEnabled(False)
        ui.btn_check_conn.setText(tr("Проверка…"))
        key = ui.input_api_key.text().strip()
        url = ui.input_osm.text().strip()
        timeout = ui.input_timeout.value()
        retries = self.retry_input.value()
        run_async(self.run_checks, self.checks_done, key, url, timeout, retries)

    @staticmethod
    def run_checks(key: str, url: str, timeout: int, retries: int = 0) -> list:
        return [
            (name, *api.test_connection(
                name, openweather_key=key, overpass_url=url, timeout=timeout,
                retries=retries,
            ))
            for name in api.SERVICES
        ]

    def checks_done(self, results: Optional[list], error: Optional[Exception]) -> None:
        self.ui.btn_check_conn.setEnabled(True)
        self.ui.btn_check_conn.setText(tr("Проверить соединение"))
        if error is not None:
            fail(self, error_text(error))
            return
        lines = [f"{'✓' if ok else '✗'} {name}: {message}" for name, ok, message in results]
        info(self, "\n".join(lines), "Проверка соединения")


AUTOSYNC_DELAY_MS = 5000
CHANGE_SYNC_INTERVAL_MS = 30000
QUEUED_ROUTE_SAVE_TEXT = (
    "Нет соединения с MySQL. Маршрут сохранён на этом компьютере и будет отправлен "
    "на сервер, когда соединение появится."
)
QUEUED_ROUTE_DELETE_TEXT = (
    "Нет соединения с MySQL. Удаление сохранено на этом компьютере и будет отправлено "
    "на сервер, когда соединение появится."
)
QUEUED_REVIEW_TEXT = (
    "Нет соединения с MySQL. Отзыв сохранён на этом компьютере и будет отправлен "
    "на сервер, когда соединение появится."
)
QUEUED_TOUR_TEXT = (
    "Нет соединения с MySQL. Тур сохранён на этом компьютере и будет отправлен "
    "на сервер, когда соединение появится."
)


class ChangeSync(QObject):
    """Периодически отправляет офлайн-очередь изменений маршрутов, когда MySQL доступен."""

    def __init__(self) -> None:
        super().__init__()
        self._busy = False
        self._timer = QTimer(self)
        self._timer.setInterval(CHANGE_SYNC_INTERVAL_MS)
        self._timer.timeout.connect(self.run)
        self._timer.start()
        QTimer.singleShot(AUTOSYNC_DELAY_MS, self.run)

    def run(self) -> None:
        if self._busy:
            return
        try:
            if ChangeQueueRepo.pending_count() == 0:
                return
        except Exception:
            log.warning("Не удалось прочитать офлайн-очередь", exc_info=True)
            return
        self._busy = True
        run_async(services.flush_change_queue, self.done)

    def done(self, result: Optional[dict], error: Optional[Exception]) -> None:
        self._busy = False
        if error is not None:
            log.warning("Синхронизация очереди изменений не выполнена", exc_info=error)
            return
        if not result or not (result["applied"] or result["conflicts"] or result["failed"]):
            return  # сервер всё ещё недоступен или очередь пуста: молча ждём
        parts = []
        if result["applied"]:
            parts.append(f"отправлено: {result['applied']}")
        if result["conflicts"]:
            parts.append(f"отклонено (на сервере более новая версия): {result['conflicts']}")
        if result["failed"]:
            parts.append(f"ошибок: {result['failed']}")
        text = "Синхронизация изменений: " + "; ".join(parts)
        has_problems = bool(result["conflicts"] or result["failed"])
        parent = QApplication.activeWindow()
        if parent is None:
            # Нет активного окна: не открываем модальное окно поверх работы, пишем только в журнал.
            NotificationRepo.add("Предупреждение" if has_problems else "Успех", "Синхронизация", text)
            return
        (warn if has_problems else info)(parent, text, "Синхронизация")


class AutoSync(QObject):
    """Выполняет очередь синхронизации при появлении соединения."""

    def __init__(self) -> None:
        super().__init__()
        network().changed.connect(self.on_changed)

    def on_changed(self, online: bool) -> None:
        if online:
            QTimer.singleShot(AUTOSYNC_DELAY_MS, self.run)

    def run(self) -> None:
        run_async(api.process_queue, self.done)

    @staticmethod
    def done(results: Optional[list], error: Optional[Exception]) -> None:
        if error is not None:
            fail(None, error_text(error), "Автоматическая синхронизация")
            return
        if not results:
            return
        completed = sum(1 for item in results if item["status"] == api.STATUS_DONE)
        grouped: dict[tuple[str, str, str], int] = {}
        for item in results:
            key = (item["service"], item["status"], item["message"])
            grouped[key] = grouped.get(key, 0) + 1
        details = [
            f"{service}: {status}"
            + (f" ×{count}" if count > 1 else "")
            + (f" — {message}" if message else "")
            for (service, status, message), count in grouped.items()
        ]
        info(
            None,
            tr_fmt("Выполнено {done} из {total} запросов.\n\n", done=completed, total=len(results)) + "\n".join(details),
            "Результат автоматической синхронизации",
        )


BaseWindow.tab_windows = {
    0: RouteDirectoryWindow, 1: TourListWindow, 2: ImportWindow, 3: SyncWindow,
    4: UsersWindow, 5: AuditWindow, 6: SettingsWindow,
}


_login_window: Optional[LoginWindow] = None


def show_login(auto_remembered: bool = True) -> Optional[LoginWindow]:
    global _login_window
    if auto_remembered and services.remembered_user_login() is not None:
        window = RouteDirectoryWindow()
        window.showMaximized()
        return None
    _login_window = LoginWindow()
    _login_window.show()
    return _login_window


def logout() -> None:
    session = get_session()
    if session and not session.is_guest:
        try:
            AuditRepo.log("Выход", "Успех", session.user_id, session.login)
        except DatabaseError:
            log.exception("Не удалось записать выход в журнал")
    services.set_session(None)
    for widget in QApplication.topLevelWidgets():
        if isinstance(widget, BaseWindow):
            widget.close_silently()
    show_login(False)


BaseWindow.logout_handler = logout


LOG_LEVEL_ENV = "LP_LOG_LEVEL"
ALLOWED_LOG_LEVELS = ("DEBUG", "INFO", "WARNING", "ERROR")


def resolve_log_level(value: Optional[str]) -> int:
    """Уровень из LP_LOG_LEVEL; неизвестное значение даёт INFO."""
    name = (value or "").strip().upper()
    return getattr(logging, name) if name in ALLOWED_LOG_LEVELS else logging.INFO


def setup_logging() -> None:
    log_path = DATA_DIR / "app.log"
    log_path.parent.mkdir(parents=True, exist_ok=True)
    root_logger = logging.getLogger()
    level = resolve_log_level(os.getenv(LOG_LEVEL_ENV))
    root_logger.setLevel(level)
    if not any(
        getattr(handler, "baseFilename", None) == str(log_path.resolve())
        for handler in root_logger.handlers
    ):
        handler = RotatingFileHandler(
            log_path, maxBytes=5 * 1024 * 1024, backupCount=3, encoding="utf-8"
        )
        handler.setLevel(level)
        handler.addFilter(SensitiveDataFilter())
        handler.setFormatter(JsonLogFormatter())
        root_logger.addHandler(handler)


class SensitiveDataFilter(logging.Filter):
    _secret = re.compile(
        r"(?i)\b(password|passwd|token|api[_-]?key|secret|appid|authorization|"
        r"e-?mail|phone|user[_-]?(?:name|email|login))"
        r"(\s*[=:]\s*)([^\s,;&]+)"
    )

    def filter(self, record: logging.LogRecord) -> bool:
        message = record.getMessage()
        record.msg = self._secret.sub(r"\1\2[REDACTED]", message)
        record.args = ()
        return True


class JsonLogFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        payload = {
            "timestamp": datetime.fromtimestamp(record.created).astimezone().isoformat(
                timespec="milliseconds"
            ),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        if record.exc_info:
            exception = self.formatException(record.exc_info)
            payload["exception"] = SensitiveDataFilter._secret.sub(
                r"\1\2[REDACTED]", exception
            )
        return json.dumps(payload, ensure_ascii=False)


def filter_log_lines(lines: list[str], query: str) -> list[str]:
    needle = query.strip().casefold()
    return [line for line in lines if needle in line.casefold()] if needle else list(lines)


SHORTCUT_DEFAULTS = {
    "save": "Ctrl+S",
    "find": "Ctrl+F",
    "import": "Ctrl+Shift+I",
    "export": "Ctrl+Shift+E",
    "sync": "Ctrl+Shift+S",
    "cache": "Ctrl+Shift+C",
}


def shortcut_preferences(settings: Optional[QSettings] = None) -> dict[str, str]:
    settings = settings or QSettings()
    return {
        name: str(settings.value(f"shortcuts/{name}", default))
        for name, default in SHORTCUT_DEFAULTS.items()
    }


def save_shortcut_preferences(
    shortcuts: dict[str, str], settings: Optional[QSettings] = None
) -> None:
    if set(shortcuts) != set(SHORTCUT_DEFAULTS):
        raise ValueError("Набор сочетаний клавиш неполон")
    normalized = {
        name: QKeySequence(shortcut).toString(QKeySequence.SequenceFormat.PortableText)
        for name, shortcut in shortcuts.items()
    }
    if any(not shortcut for shortcut in normalized.values()):
        raise ValueError("Для каждого действия задайте сочетание клавиш")
    if len(set(shortcut.casefold() for shortcut in normalized.values())) != len(normalized):
        raise ValueError("Одно сочетание нельзя назначить нескольким действиям")
    settings = settings or QSettings()
    for name, shortcut in normalized.items():
        settings.setValue(f"shortcuts/{name}", shortcut)


def bind_shortcut(window: QWidget, action: str, callback) -> None:
    sequence = shortcut_preferences().get(action, "")
    if not sequence:
        return
    shortcut = QShortcut(QKeySequence(sequence), window)
    shortcut.setContext(Qt.ShortcutContext.WindowShortcut)
    shortcut.activated.connect(callback)


class ShortcutSettingsDialog(QDialog):
    def __init__(self, parent: QWidget) -> None:
        super().__init__(parent)
        self.ui = Ui_ShortcutSettingsDialog()
        self.ui.setupUi(self)
        preferences = shortcut_preferences()
        self._edits = {
            "save": self.ui.shortcutSave,
            "find": self.ui.shortcutFind,
            "import": self.ui.shortcutImport,
            "export": self.ui.shortcutExport,
            "sync": self.ui.shortcutSync,
            "cache": self.ui.shortcutCache,
        }
        for name, edit in self._edits.items():
            edit.setKeySequence(QKeySequence(preferences[name]))
        self.ui.btn_save.clicked.connect(self.save)
        self.ui.btn_cancel.clicked.connect(self.reject)

    def save(self) -> None:
        values = {
            name: edit.keySequence().toString(QKeySequence.SequenceFormat.PortableText)
            for name, edit in self._edits.items()
        }
        try:
            save_shortcut_preferences(values)
        except ValueError as exc:
            warn(self, str(exc), "Неверные сочетания клавиш")
            return
        info(self, "Настройки сохранены. Для применения закройте и заново откройте нужный раздел.")
        self.accept()


class LogViewerDialog(QDialog):
    MAX_READ_BYTES = 5 * 1024 * 1024

    def __init__(self, parent: QWidget) -> None:
        super().__init__(parent)
        self.ui = Ui_LogViewerDialog()
        self.ui.setupUi(self)
        self._lines: list[str] = []
        self.search_input = self.ui.searchInput
        self.refresh_button = self.ui.btn_refresh
        self.export_button = self.ui.btn_export
        self.log_view = self.ui.logView
        self.search_input.textChanged.connect(self.apply_filter)
        self.refresh_button.clicked.connect(self.load_log)
        self.export_button.clicked.connect(self.export_log)
        self.ui.btn_close.clicked.connect(self.accept)
        self.journal_button = QPushButton(tr("Журнал уведомлений"))
        self.journal_button.clicked.connect(lambda: NotificationJournalDialog(self).exec())
        _row = self.export_button.parentWidget().layout()
        if isinstance(_row, QBoxLayout):
            _row.insertWidget(_row.indexOf(self.export_button), self.journal_button)
        else:
            _row.addWidget(self.journal_button)
        self.load_log()

    def load_log(self) -> None:
        path = DATA_DIR / "app.log"
        try:
            if not path.exists():
                self._lines = []
            else:
                with path.open("rb") as handle:
                    handle.seek(0, 2)
                    size = handle.tell()
                    handle.seek(max(0, size - self.MAX_READ_BYTES))
                    data = handle.read().decode("utf-8", errors="replace")
                self._lines = data.splitlines()
                if size > self.MAX_READ_BYTES and self._lines:
                    self._lines = self._lines[1:]
        except OSError as exc:
            fail(self, tr_fmt("Не удалось прочитать журнал приложения: {error}", error=exc))
            return
        self.apply_filter()

    def apply_filter(self, *_args: Any) -> None:
        lines = filter_log_lines(self._lines, self.search_input.text())
        self.log_view.setPlainText("\n".join(lines))
        self.export_button.setEnabled(bool(lines))

    def export_log(self) -> None:
        lines = filter_log_lines(self._lines, self.search_input.text())
        if not lines:
            warn(self, "Нет строк для экспорта", "Экспорт журнала")
            return

        def writer(path: str) -> None:
            try:
                Path(path).write_text("\n".join(lines) + "\n", encoding="utf-8")
            except OSError as exc:
                raise services.FileAccessError(tr_fmt("Не удалось сохранить журнал: {error}", error=exc)) from exc

        path = save_file(self, "Сохранить журнал приложения", "app.log", "Журнал (*.log);;Текст (*.txt)", writer)
        if path:
            info(self, tr_fmt("Строк сохранено: {count}", count=len(lines)))


class NotificationJournalDialog(QDialog):
    """Последние уведомления, показанные пользователю (успех, предупреждение, ошибка)."""

    def __init__(self, parent: QWidget) -> None:
        super().__init__(parent)
        self.setWindowTitle(tr("Журнал уведомлений"))
        self.resize(720, 480)
        layout = QVBoxLayout(self)
        self.view = QPlainTextEdit(self)
        self.view.setReadOnly(True)
        layout.addWidget(self.view)
        buttons = QHBoxLayout()
        refresh = QPushButton(tr("Обновить"))
        refresh.clicked.connect(self.reload)
        close = QPushButton(tr("Закрыть"))
        close.clicked.connect(self.accept)
        buttons.addStretch(1)
        buttons.addWidget(refresh)
        buttons.addWidget(close)
        layout.addLayout(buttons)
        self.reload()

    def reload(self) -> None:
        try:
            rows = NotificationRepo.recent(200)
        except Exception as exc:  # показываем причину, а не падаем
            self.view.setPlainText(tr("Не удалось прочитать журнал уведомлений: {error}").format(error=exc))
            return
        lines = [f"{row['created_at']}  [{row['kind']}]  {row['title']}: {row['body']}" for row in rows]
        self.view.setPlainText("\n".join(lines) if lines else tr("Уведомлений пока нет"))


class AdminStatsDialog(QDialog):
    REFRESH_MS = 3000
    LABELS = {
        "routes": "Маршруты",
        "tours": "Туры",
        "users": "Пользователи",
        "imports": "Импорты",
        "reviews": "Отзывы",
        "errors": "Ошибки API",
    }

    def __init__(self, parent: QWidget) -> None:
        super().__init__(parent)
        services.require_admin(get_session())
        self.ui = Ui_AdminStatsDialog()
        self.ui.setupUi(self)
        self._busy = False
        self._values: dict[str, int] = {}

        # ── Счётчики (добавляем в начало layout из .ui) ──
        counters_widget = QFrame()
        counters_layout = QGridLayout(counters_widget)
        self.counter_labels = {}
        for i, (key, label) in enumerate(self.LABELS.items()):
            title_label = QLabel(tr(label))
            title_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            value_label = QLabel("0")
            value_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            value_label.setObjectName(f"value_{key}")
            self.counter_labels[key] = value_label
            counter_frame = QFrame()
            counter_frame.setObjectName(f"counter_{key}")
            cf_layout = QGridLayout(counter_frame)
            cf_layout.addWidget(title_label, 0, 0)
            cf_layout.addWidget(value_label, 1, 0)
            row, col = divmod(i, 3)
            counters_layout.addWidget(counter_frame, row, col)
        self.layout().insertWidget(0, counters_widget)

        # ── Столбчатая диаграмма (chartView из .ui) ──
        self._bar_set = QBarSet(tr("Количество"))
        self._bar_series = QBarSeries()
        self._bar_series.setLabelsVisible(True)
        self._bar_series.setLabelsPosition(
            QAbstractBarSeries.LabelsPosition.LabelsOutsideEnd
        )
        self._bar_series.append(self._bar_set)
        self._bar_chart = QChart()
        self._bar_chart.addSeries(self._bar_series)
        self._bar_chart.setTitle(tr("Общая статистика"))
        self._bar_chart.legend().hide()
        self._bar_axis_x = QBarCategoryAxis()
        self._bar_axis_x.append([tr(label) for label in self.LABELS.values()])
        self._bar_axis_x.setLabelsAngle(-30)
        self._bar_axis_y = QValueAxis()
        self._bar_axis_y.setLabelFormat("%d")
        self._bar_chart.addAxis(self._bar_axis_x, Qt.AlignmentFlag.AlignBottom)
        self._bar_chart.addAxis(self._bar_axis_y, Qt.AlignmentFlag.AlignLeft)
        self._bar_series.attachAxis(self._bar_axis_x)
        self._bar_series.attachAxis(self._bar_axis_y)
        self.ui.chartView.setChart(self._bar_chart)
        self.ui.chartView.setRenderHint(QPainter.RenderHint.Antialiasing)

        # ── Круговая диаграмма (pieChartView из .ui) ──
        self._pie_series = QPieSeries()
        self._pie_series.setLabelsVisible(True)
        self._pie_series.setLabelsPosition(QPieSlice.LabelPosition.LabelInsideHorizontal)
        self._pie_chart = QChart()
        self._pie_chart.addSeries(self._pie_series)
        self._pie_chart.setTitle(tr("Маршруты по типам"))
        self._pie_chart.legend().setVisible(True)
        self._pie_chart.legend().setAlignment(Qt.AlignmentFlag.AlignBottom)
        self.ui.pieChartView.setChart(self._pie_chart)
        self.ui.pieChartView.setRenderHint(QPainter.RenderHint.Antialiasing)

        # ── Кнопка обновления и метка времени (из .ui) ──
        self.refresh_button = self.ui.btn_refresh
        self.refresh_button.clicked.connect(lambda: self.refresh_stats(manual=True))
        self.updated_label = self.ui.updatedAt

        self.resize(900, 650)

        self._theme_watcher = theme_watcher()
        self._theme_watcher.changed.connect(self.apply_chart_theme)
        self.apply_chart_theme()
        self._timer = QTimer(self)
        self._timer.setInterval(self.REFRESH_MS)
        self._timer.timeout.connect(self.refresh_stats)
        self._timer.start()
        self.refresh_stats()

    def apply_chart_theme(self, theme: Optional[str] = None) -> None:
        theme = theme or current_theme()
        chart_theme = (
            QChart.ChartTheme.ChartThemeDark
            if theme == "dark"
            else QChart.ChartTheme.ChartThemeLight
        )
        self._bar_chart.setTheme(chart_theme)
        self._pie_chart.setTheme(chart_theme)

    @staticmethod
    def fetch_stats() -> dict[str, int]:
        values = AdminStatsRepo.summary()
        values.update(api.request_stats())
        return values

    @staticmethod
    def fetch_pie_data() -> list[tuple[str, int]]:
        """Данные для круговой диаграммы: распределение маршрутов по типам."""
        return AdminStatsRepo.routes_by_type()

    def refresh_stats(self, manual: bool = False) -> None:
        if self._busy:
            return
        self._busy = True
        self.refresh_button.setEnabled(False)

        def _load_all():
            values = self.fetch_stats()
            pie = self.fetch_pie_data()
            return values, pie

        run_async(_load_all, lambda result, error: self.stats_loaded(result, error, manual))

    def stats_loaded(
        self,
        result: Optional[tuple],
        error: Optional[Exception],
        manual: bool = False,
    ) -> None:
        self._busy = False
        self.refresh_button.setEnabled(True)
        if error is not None:
            self.updated_label.setText(tr("Ошибка обновления статистики"))
            if manual:
                fail(self, error_text(error))
            return
        if result is None:
            return
        values, pie_data = result
        self._values = {key: int(values.get(key, 0)) for key in self.LABELS}

        # Обновляем счётчики
        for key in self.LABELS:
            if key in self.counter_labels:
                self.counter_labels[key].setText(str(self._values.get(key, 0)))

        # ── Столбчатая диаграмма: маршруты, туры, пользователи, импорты ──
        bar_keys = ["routes", "tours", "users", "imports"]
        bar_labels = [tr(self.LABELS[k]) for k in bar_keys]
        bar_values = [self._values[k] for k in bar_keys]
        self._bar_series.clear()
        self._bar_set = QBarSet(tr("Количество"))
        self._bar_set.append(bar_values)
        self._bar_series.append(self._bar_set)
        self._bar_axis_x.clear()
        self._bar_axis_x.append(bar_labels)
        self._bar_axis_y.setRange(0, max(1, *bar_values))
        self._bar_axis_y.applyNiceNumbers()

        # ── Круговая диаграмма: распределение маршрутов по типам ──
        self._pie_series.clear()
        pie_colors = [
            QColor("#2ecc71"), QColor("#3498db"), QColor("#9b59b6"),
            QColor("#e67e22"), QColor("#1abc9c"), QColor("#e74c3c"),
        ]
        for idx, (label, val) in enumerate(pie_data):
            if val > 0:
                slice_ = QPieSlice(tr(label), val)
                slice_.setColor(pie_colors[idx % len(pie_colors)])
                slice_.setLabelVisible(True)
                slice_.setExploded(False)
                self._pie_series.append(slice_)

        timestamp = datetime.now().astimezone().strftime("%d.%m.%Y %H:%M:%S")
        self.updated_label.setText(tr("Обновлено: {timestamp}").format(timestamp=timestamp))


def qt_message_handler(mode: QtMsgType, _context: Any, message: str) -> None:
    """Предупреждения Qt пишутся в журнал приложения; для шрифтов добавляется стек вызовов."""
    if mode == QtMsgType.QtDebugMsg or mode == QtMsgType.QtInfoMsg or "propagateSizeHints" in message:
        return
    if "setPointSize" in message:
        log.warning("Qt: %s\n%s", message, "".join(traceback.format_stack(limit=15)))
    else:
        log.warning("Qt: %s", message)


def excepthook(exc_type, exc, tb) -> None:
    log.error("Необработанное исключение", exc_info=(exc_type, exc, tb))
    if QApplication.instance() is not None:
        QMessageBox.critical(
            None, tr("Непредвиденная ошибка"),
            tr("Непредвиденная ошибка. Подробности записаны в файл data/app.log."),
        )


def run_backup_cli(argv: list[str]) -> int:
    """Бэкап без окна (для системного расписания): --backup daily|weekly|monthly [--force]."""
    import backups
    kind = argv[0] if argv else ""
    if kind not in backups.KINDS:
        print("Использование: --backup daily|weekly|monthly [--force]", file=sys.stderr)
        return 2
    init_sqlite()
    s = backups.load_settings()
    if "--force" not in argv and not backups.is_due(kind, s):
        return 0
    label = backups.KIND_LABELS[kind]
    try:
        result = backups.make_backup(kind, s, backups.encryption_password())
    except Exception as exc:  # BackupError и ошибки подключения к базе: в обоих случаях уведомляем и выходим с кодом 1
        print(f"Бэкап не создан: {exc}", file=sys.stderr)
        log.error("Бэкап %s не создан: %s", kind, exc)
        notifier.notify_backup_result(s.telegram_chat_id, label, False, str(exc))
        return 1
    print(f"Бэкап создан: {result.path}")
    for warning in result.warnings:
        print(f"  ! {warning}")
    summary = f"Создан {result.path.name}"
    if result.verify_ok is False:
        summary += f"; проверка восстановления не пройдена: {result.verify_message}"
    notifier.notify_backup_result(s.telegram_chat_id, label, result.verify_ok is not False, summary)
    return 0 if result.verify_ok is not False else 1


def run_restore_cli(argv: list[str]) -> int:
    """Восстановление: --restore <архив> [--yes]. Без --yes только показывает план."""
    import backups
    if not argv:
        print("Использование: --restore <архив> [--yes]", file=sys.stderr)
        return 2
    init_sqlite()
    password = backups.encryption_password() if argv[0].endswith(".enc") else ""
    try:
        print(backups.restore_archive(Path(argv[0]), password, yes="--yes" in argv))
    except backups.BackupError as exc:
        print(f"Восстановление не выполнено: {exc}", file=sys.stderr)
        return 1
    return 0


def run_scheduler_cli() -> int:
    init_sqlite()
    try:
        ok, message = check_mysql_connection()
    except Exception as exc:
        ok, message = False, str(exc)
    if not ok:
        print(f"Нет соединения с базой данных: {message}", file=sys.stderr)
        return 1
    print("Расписание бэкапов запущено. Остановка: Ctrl+C.")
    try:
        backup_scheduler.run_forever()
    except KeyboardInterrupt:
        pass
    return 0


def run_check_db_cli() -> int:
    from dbsetup import check_connection
    db = config.DB_CONFIG
    result = check_connection(db["host"], int(db["port"]), db["user"], db["password"], db["database"])
    print(result.message)
    for line in result.lines:
        print(line)
    return 0 if result.ok else 1


def main() -> int:
    if len(sys.argv) > 1 and sys.argv[1] == "--verify-backup":
        # Режим для расписания: проверка восстановления без окна. Код выхода 0 — копия верна.
        setup_logging()
        import backup_verify
        return backup_verify.run_cli(sys.argv[2:])
    if len(sys.argv) > 1 and sys.argv[1] == "--backup":
        setup_logging()
        return run_backup_cli(sys.argv[2:])
    if len(sys.argv) > 1 and sys.argv[1] == "--restore":
        setup_logging()
        return run_restore_cli(sys.argv[2:])
    if len(sys.argv) > 1 and sys.argv[1] == "--scheduler":
        # Расписание бэкапов без окна: работает до остановки процесса (Ctrl+C).
        setup_logging()
        return run_scheduler_cli()
    if len(sys.argv) > 1 and sys.argv[1] == "--check-db":
        # Проверка подключения к базе из .env без окна. Код выхода 0 — подключение работает.
        setup_logging()
        return run_check_db_cli()
    setup_logging()
    qInstallMessageHandler(qt_message_handler)
    app = QApplication(sys.argv)
    app.setApplicationName("Легенды Пармы")
    app.setOrganizationName("LegendsParma")
    import os as _os
    _icon_ico = _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "icons", "logo.ico")
    _icon_png = _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "icons", "logo.png")
    _icon_file = _icon_ico if _os.path.isfile(_icon_ico) else _icon_png if _os.path.isfile(_icon_png) else None
    if _icon_file:
        app.setWindowIcon(QIcon(_icon_file))
    initialize_language(app)
    sys.excepthook = excepthook

    init_sqlite()
    purged_cache_entries = api.cache_cleanup()
    if purged_cache_entries:
        log.info("Удалены устаревшие записи кеша API: %d", purged_cache_entries)
    while True:
        ok, message = check_mysql_connection()
        if ok:
            break
        choice = ask_after_connection_error(message)
        if choice == SETTINGS:
            DbConnectionDialog(None).exec()
        elif choice != RETRY:
            return 1
    start_background_pool()
    backup_scheduler.start_background()
    try:
        services.purge_trash()
    except DatabaseError:
        log.exception("Не удалось очистить корзину")

    network()
    auto_sync = AutoSync()
    change_sync = ChangeSync()
    run_async(api.probe_online, lambda _result, _error: None)
    show_login()
    code = app.exec()
    del auto_sync
    del change_sync
    return code


if __name__ == "__main__":
    sys.exit(main())
