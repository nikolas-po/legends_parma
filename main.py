"""Легенды Пармы: окна приложения и точка входа."""
from __future__ import annotations

import functools
import html
import logging
import re
import sys
from pathlib import Path
from typing import Any, Optional

from PySide6.QtCore import QDate, QEvent, QLibraryInfo, QObject, Qt, QTranslator
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QFileDialog,
    QLineEdit,
    QListWidgetItem,
    QMainWindow,
    QMessageBox,
    QSizePolicy,
)

import api
import services
from config import BASE_DIR, SOFT_DELETE_DAYS, now
from connection import (
    AuditRepo,
    DatabaseError,
    ReserveRepo,
    ReviewRepo,
    RouteRepo,
    TourRepo,
    UserRepo,
    check_mysql_connection,
    init_sqlite,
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
from ui.add_review_window_ui import Ui_MainWindow as Ui_AddReview
from ui.audit_log_window_ui import Ui_MainWindow as Ui_Audit
from ui.create_route_window_ui import Ui_MainWindow as Ui_CreateRoute
from ui.create_tour_window_ui import Ui_MainWindow as Ui_CreateTour
from ui.export_data_window_ui import Ui_MainWindow as Ui_Export
from ui.export_gpx_window_ui import Ui_MainWindow as Ui_Gpx
from ui.import_data_window_ui import Ui_MainWindow as Ui_Import
from ui.login_window_ui import Ui_LoginWindow
from ui.register_window_ui import Ui_RegWindow
from ui.route_card_window_ui import Ui_mainWindow as Ui_RouteCard
from ui.route_directory_window_ui import Ui_MainWindow as Ui_Routes
from ui.set_api_hash_window_ui import Ui_MainWindow as Ui_Settings
from ui.sinhr_window_ui import Ui_MainWindow as Ui_Sync
from ui.tour_card_window_ui import Ui_MainWindow as Ui_TourCard
from ui.tour_list_window_ui import Ui_MainWindow as Ui_Tours
from ui.users_window_ui import Ui_MainWindow as Ui_Users
from ui_common import (
    STATE_EMPTY,
    STATE_NORMAL,
    BaseWindow,
    ListWindow,
    SearchDelay,
    choose,
    confirm,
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
    pair_html,
    render_route_map,
    run_async,
    selected_id,
    set_banner,
    setup_table,
    show_validation,
    stars,
    table_item,
    warn,
)

log = logging.getLogger("legends_parma")

RIGHT = Qt.AlignmentFlag.AlignRight
CENTER = Qt.AlignmentFlag.AlignHCenter
GREY = "#A39E94"


class LoginWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.ui = Ui_LoginWindow()
        self.ui.setupUi(self)
        self.setWindowTitle("Легенды Пармы — вход")
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose, True)
        ui = self.ui
        ui.passw_in.setEchoMode(QLineEdit.EchoMode.Password)
        remembered = services.remembered_login()
        if remembered:
            ui.login_in.setText(remembered)
            ui.checkBox_remember.setChecked(True)
        ui.login_btn.clicked.connect(self.do_login)
        ui.login_in.returnPressed.connect(ui.passw_in.setFocus)
        ui.passw_in.returnPressed.connect(self.do_login)
        ui.guest_btn.clicked.connect(self.do_guest)
        ui.reg_btn.clicked.connect(self.open_register)

    def set_busy(self, busy: bool) -> None:
        for widget in (self.ui.login_btn, self.ui.guest_btn, self.ui.reg_btn):
            widget.setEnabled(not busy)
        self.ui.login_btn.setText("Проверка…" if busy else "Войти")

    def do_login(self) -> None:
        ui = self.ui
        login, password = ui.login_in.text().strip(), ui.passw_in.text()
        mark_invalid(ui.login_in, not login, "Введите логин")
        mark_invalid(ui.passw_in, not password, "Введите пароль")
        if not login or not password:
            warn(self, "Введите логин и пароль")
            return
        self.set_busy(True)
        run_async(services.authenticate, self._login_done, login, password)

    def _login_done(self, session: Any, error: Optional[Exception]) -> None:
        self.set_busy(False)
        ui = self.ui
        if error is not None:
            if isinstance(error, DatabaseError):
                fail(self, str(error))
            else:
                mark_invalid(ui.passw_in, True)
                ui.passw_in.clear()
                warn(self, error_text(error), "Вход не выполнен")
            return
        mark_invalid(ui.login_in, False)
        mark_invalid(ui.passw_in, False)
        services.remember_login(ui.login_in.text().strip() if ui.checkBox_remember.isChecked() else None)
        open_main_window(self)

    def do_guest(self) -> None:
        services.guest_session()
        open_main_window(self)

    def open_register(self) -> None:
        self._register_window = RegisterWindow(self)
        self._register_window.show()
        self.hide()


class RegisterWindow(QMainWindow):
    def __init__(self, login_window: LoginWindow) -> None:
        super().__init__()
        self._login_window = login_window
        self.ui = Ui_RegWindow()
        self.ui.setupUi(self)
        self.setWindowTitle("Легенды Пармы — регистрация")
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
            show_validation(self, exc.errors, fields)
            return
        show_validation_reset(fields)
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


def open_main_window(source: QMainWindow) -> None:
    window = RouteDirectoryWindow()
    window.showMaximized()
    source.close()


class RouteDirectoryWindow(ListWindow):
    TAB_INDEX = 0

    def __init__(self) -> None:
        super().__init__(Ui_Routes)
        ui = self.ui
        session = get_session()
        self._routes: dict[int, dict] = {}
        self._can_write = bool(session and not session.is_guest)
        setup_table(ui.tableWidget, sortable=True)
        ui.typeSelect.addItems(ROUTE_TYPES)
        ui.chk_deleted.setVisible(bool(session and session.is_admin))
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
        ui.typeSelect.currentIndexChanged.connect(lambda _i: self.reload())
        ui.regionSelect.currentIndexChanged.connect(lambda _i: self.reload())
        ui.chk_deleted.toggled.connect(lambda _c: self.reload())
        self._search = SearchDelay(self, ui.searchInput)
        self.on_select()
        self.reload()

    def filters(self) -> dict:
        ui = self.ui
        return {
            "search": ui.searchInput.text().strip(),
            "route_type": ui.typeSelect.currentText() if ui.typeSelect.currentIndex() > 0 else "",
            "region": ui.regionSelect.currentText() if ui.regionSelect.currentIndex() > 0 else "",
            "show_deleted": ui.chk_deleted.isVisible() and ui.chk_deleted.isChecked(),
        }

    @staticmethod
    def fetch(filters: dict) -> dict:
        return {
            "routes": RouteRepo.list(**filters),
            "regions": RouteRepo.regions(),
            "total": RouteRepo.count(filters["show_deleted"]),
        }

    def reload(self) -> None:
        self.load(self.fetch, self.show_routes, self.filters())

    def show_routes(self, data: dict) -> None:
        ui = self.ui
        self.update_regions(data["regions"])
        routes = data["routes"]
        self._routes = {r["id"]: r for r in routes}
        ui.footerLabel.setText(f"Показано {len(routes)} из {data['total']}")
        if not routes:
            filtered = any(self.filters().values())
            ui.lblEmptyTitle.setText("Ничего не найдено" if filtered else "Маршрутов пока нет")
            ui.lblEmptySub.setText(
                "Измените фильтры" if filtered else "Добавьте первый маршрут кнопкой «+ Новый маршрут»"
            )
            fill_table(ui.tableWidget, [])
            self.on_select()
            self.set_state(STATE_EMPTY)
            return
        rows = []
        for route in routes:
            deleted = bool(route["is_deleted"])
            rating = float(route["avg_rating"])
            cells = [
                table_item(route["name"] + (" (удалён)" if deleted else ""), route["name"].casefold(), route["id"]),
                table_item(route["route_type"]),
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
        self.set_state(STATE_NORMAL)

    def update_regions(self, regions: list[str]) -> None:
        combo = self.ui.regionSelect
        current = combo.currentText() if combo.currentIndex() > 0 else ""
        combo.blockSignals(True)
        while combo.count() > 1:
            combo.removeItem(1)
        combo.addItems(regions)
        index = combo.findText(current) if current else 0
        combo.setCurrentIndex(max(index, 0))
        combo.blockSignals(False)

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
        ui = self.ui
        route = self.current_route()
        session = get_session()
        ui.lbl_name.setText(pair_html("Название:", route["name"] if route else "—"))
        ui.lbl_type.setText(pair_html("Тип:", route["route_type"] if route else "—"))
        ui.lbl_length.setText(
            pair_html("Протяжённость:", f"{fmt_num(route['distance_km'])} км" if route else "—")
        )
        ui.btn_open.setEnabled(route is not None)
        deleted = bool(route and route["is_deleted"])
        can_edit = bool(route and session and session.can_edit_route(route["user_account_id"]))
        can_restore = bool(deleted and session and session.is_admin)
        ui.btn_edit.setEnabled(can_edit and not deleted)
        ui.btn_delete.setText("Восстановить" if deleted else "Удалить")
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
        else:
            if not confirm(
                self,
                f"Маршрут «{route['name']}» будет перемещён в корзину и удалён окончательно "
                f"через {SOFT_DELETE_DAYS} дней. Продолжить?",
                "Удаление маршрута",
            ):
                return
            services.delete_route(session, route)
        self.reload()


def fetch_route_card(route_id: int) -> dict:
    return {
        "route": RouteRepo.get(route_id),
        "points": RouteRepo.get_points(route_id),
        "reviews": ReviewRepo.list_for_route(route_id),
    }


class RouteCardWindow(BaseWindow):
    def __init__(self, route_id: int) -> None:
        super().__init__(Ui_RouteCard, nested=True)
        self.route_id = route_id
        self._route: Optional[dict] = None
        self._points: list[dict] = []
        self._nearby: list[dict] = []
        ui = self.ui
        for label in (ui.lbl_p1_coords, ui.lbl_p2_name, ui.lbl_p2_coords, ui.lbl_review_author):
            label.hide()
        for label in (ui.lbl_p1_name, ui.lbl_review_text, ui.lbl_route_desc):
            label.setTextFormat(Qt.TextFormat.RichText)
            label.setWordWrap(True)
        ui.lbl_map_placeholder.setText("")
        ui.lbl_map_placeholder.setAlignment(Qt.AlignmentFlag.AlignCenter)
        ui.lbl_map_placeholder.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Ignored)
        ui.lbl_map_placeholder.setMinimumSize(240, 180)
        ui.lbl_map_placeholder.installEventFilter(self)
        ui.point2Frame.hide()
        ui.lbl_temp.setText("—")
        ui.lbl_weather_desc.setText("Загрузка…")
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
        ui.btn_delete.setVisible(can_edit and not deleted or bool(deleted and session and session.is_admin))
        ui.btn_delete.setText("Восстановить" if deleted else "Удалить")
        for button in (ui.btn_export, ui.btn_schedule, ui.btn_leave_review):
            button.setVisible(logged_in and not deleted)

    def loaded(self, data: Optional[dict], error: Optional[Exception]) -> None:
        if error is not None or not data or data["route"] is None:
            fail(self, error_text(error) if error else "Маршрут не найден")
            self.close()
            return
        route, points, reviews = data["route"], data["points"], data["reviews"]
        self._route, self._points = route, points
        ui = self.ui
        deleted = bool(route["is_deleted"])
        ui.lbl_route_title.setText(route["name"] + (" (удалён)" if deleted else ""))
        ui.lbl_route_props.setText(
            f"{route['route_type']} · {fmt_num(route['distance_km'])} км · "
            f"{fmt_num(route['duration_h'])} ч · {route['region']}"
        )
        self.show_description(route.get("description") or "", "")
        self.show_points(points)
        self.show_reviews(reviews)
        self.apply_rights(route)
        self.draw_map()
        if points:
            first = points[0]
            lat, lon = float(first["latitude"]), float(first["longitude"])
            run_async(api.fetch_weather, self.weather_done, lat, lon)
            run_async(api.fetch_overpass_poi, self.poi_done, lat, lon)
            wiki_titles = [route["name"], first["reserve_name"]]
            run_async(self.fetch_wiki, self.wiki_done, wiki_titles)
        else:
            ui.lbl_weather_desc.setText("Нет точек для запроса погоды")
            ui.btn_update_weather.setEnabled(False)

    @staticmethod
    def fetch_wiki(titles: list[str]) -> dict:
        result: dict = {"extract": ""}
        for title in titles:
            result = api.fetch_wikimedia_summary(title)
            if result.get("extract") or result.get("source") == "offline":
                break
        return result

    def show_description(self, own: str, wiki: str) -> None:
        text = html.escape(own).replace("\n", "<br>") if own else ""
        if wiki:
            note = f'<span style="color:{GREY}">Википедия: </span>{html.escape(wiki)}'
            text = f"{text}<br><br>{note}" if text else note
        self.ui.lbl_route_desc.setText(text or "Описание отсутствует")

    def show_points(self, points: list[dict]) -> None:
        if not points:
            self.ui.lbl_p1_name.setText("У маршрута пока нет точек")
            return
        blocks = []
        for index, p in enumerate(points, 1):
            blocks.append(
                f'<p style="margin:0 0 6px 0"><b>{index}. {html.escape(p["name"])}</b><br>'
                f'<span style="color:#6B6560">{float(p["latitude"]):.4f}, {float(p["longitude"]):.4f}'
                f' · {float(p["altitude_m"]):g} м · {html.escape(p["reserve_name"])}</span></p>'
            )
        self.ui.lbl_p1_name.setText("".join(blocks))

    def show_reviews(self, reviews: list[dict]) -> None:
        ui = self.ui
        if not reviews:
            ui.lbl_stars.setText("Оценок пока нет")
            ui.lbl_review_text.setText("Отзывов пока нет")
            return
        average = sum(r["rating"] for r in reviews) / len(reviews)
        ui.lbl_stars.setText(f"{stars(average)} {fmt_num(average)} ({len(reviews)})")
        blocks = []
        for r in reviews[:3]:
            blocks.append(
                f'<p style="margin:0 0 6px 0"><b>{html.escape(r["author_name"])}</b> · '
                f'{fmt_date(r["review_date"])} · {stars(r["rating"])}<br>{html.escape(r["review_text"])}</p>'
            )
        if len(reviews) > 3:
            blocks.append(f'<span style="color:{GREY}">Ещё отзывов: {len(reviews) - 3}</span>')
        ui.lbl_review_text.setText("".join(blocks))

    def weather_done(self, result: Optional[dict], error: Optional[Exception]) -> None:
        ui = self.ui
        ui.btn_update_weather.setEnabled(bool(self._points))
        ui.btn_update_weather.setText("Обновить")
        result = result or {"temp": None, "error": error_text(error) if error else "Нет данных"}
        temp = result.get("temp")
        if temp is None:
            ui.lbl_temp.setText("—")
            ui.lbl_weather_desc.setText(result.get("error") or "Нет данных о погоде")
            ui.lbl_weather_cache.setText("Запрос поставлен в очередь синхронизации")
            return
        ui.lbl_temp.setText(f"{float(temp):+.0f}°C")
        parts = [str(result.get("description") or "").capitalize()]
        if result.get("wind_speed") is not None:
            parts.append(f"ветер {fmt_num(result['wind_speed'])} м/с")
        if result.get("humidity") is not None:
            parts.append(f"влажность {result['humidity']} %")
        ui.lbl_weather_desc.setText(" · ".join(p for p in parts if p))
        if result.get("_cached"):
            note = f"Из кеша от {result.get('_cached_at', '—')}"
            if result.get("_error"):
                note = f"Сервис недоступен. {note}"
            elif result.get("_stale"):
                note += " (данные устарели)"
            ui.lbl_weather_cache.setText(note)
        else:
            ui.lbl_weather_cache.setText(f"OpenWeather · обновлено {now():%H:%M}")

    def poi_done(self, result: Optional[dict], error: Optional[Exception]) -> None:
        if result:
            self._nearby = result.get("elements", [])
            self.draw_map()

    def wiki_done(self, result: Optional[dict], error: Optional[Exception]) -> None:
        if result and self._route and result.get("extract"):
            self.show_description(self._route.get("description") or "", result["extract"])

    def draw_map(self) -> None:
        label = self.ui.lbl_map_placeholder
        note = "Схема маршрута по координатам точек"
        if self._nearby:
            note += f" · объектов OSM рядом: {len(self._nearby)}"
        elif not api.is_online():
            note += " · офлайн"
        label.setPixmap(render_route_map(label.size(), self._points, self._nearby, note))

    def eventFilter(self, obj: QObject, event: QEvent) -> bool:
        if obj is self.ui.lbl_map_placeholder and event.type() == QEvent.Type.Resize:
            if self._route is not None:
                self.draw_map()
        return super().eventFilter(obj, event)

    @guarded
    def update_weather(self) -> None:
        if not self._points:
            return
        first = self._points[0]
        self.ui.btn_update_weather.setEnabled(False)
        self.ui.btn_update_weather.setText("Обновление…")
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
            self.reload()
            return
        if confirm(
            self,
            f"Маршрут «{route['name']}» будет перемещён в корзину и удалён окончательно "
            f"через {SOFT_DELETE_DAYS} дней. Продолжить?",
            "Удаление маршрута",
        ):
            services.delete_route(session, route)
            self.close()

    @guarded
    def export_gpx(self) -> None:
        self.open_child(GpxExportWindow(route_id=self.route_id, embedded=True))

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
        self._new_points: list[dict] = []
        self._existing_points: list[dict] = []
        self._dirty = False
        ui = self.ui
        ui.lbl_form_title.setText("Редактирование маршрута" if route_id else "Новый маршрут")
        ui.name_chart.setText("Редактирование маршрута" if route_id else "Создание маршрута")
        ui.combo_type.addItem("Выберите тип", None)
        for route_type in ROUTE_TYPES:
            ui.combo_type.addItem(route_type, route_type)
        ui.input_region.setEditable(True)
        ui.input_region.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
        ui.input_region.addItems(RouteRepo.region_choices())
        ui.input_region.setCurrentIndex(-1)
        ui.input_region.lineEdit().setPlaceholderText("Выберите или введите регион")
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
        ui.list_points.setReadOnly(True)
        if route_id is not None:
            self.load_route(route_id)
        self.render_points()
        ui.btn_add_point.clicked.connect(self.add_point)
        ui.btn_save.clicked.connect(self.save)
        ui.btn_back.clicked.connect(self.request_close)
        ui.btn_cancel.clicked.connect(self.request_close)
        for signal in (
            ui.input_route_name.textChanged, ui.input_region.currentTextChanged,
            ui.input_desc.textChanged, ui.combo_type.currentIndexChanged,
            ui.input_length.valueChanged, ui.input_time.valueChanged,
        ):
            signal.connect(self.mark_dirty)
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
        ui.input_region.setCurrentText(route["region"])
        ui.input_length.setValue(float(route["distance_km"]))
        ui.input_time.setValue(float(route["duration_h"]))
        ui.input_desc.setPlainText(route["description"] or "")
        self._existing_points = RouteRepo.get_points(route_id)

    def point_fields(self) -> dict:
        ui = self.ui
        return {
            "point_name": ui.input_point_name, "point_lat": ui.input_lat,
            "point_lon": ui.input_lon, "point_alt": ui.input_alt,
            "point_reserve": ui.input_reserve,
        }

    def render_points(self) -> None:
        lines = []
        for index, p in enumerate(self._existing_points + self._new_points, 1):
            reserve = p.get("reserve_name", "")
            lines.append(
                f"{index}. {p['name']} — {float(p['latitude']):.6f}, {float(p['longitude']):.6f}, "
                f"{float(p['altitude_m']):g} м, {reserve}"
            )
        self.ui.list_points.setPlainText("\n".join(lines) if lines else "Точки ещё не добавлены")

    @guarded
    def add_point(self) -> None:
        ui = self.ui
        point = {
            "name": ui.input_point_name.text().strip(),
            "latitude": ui.input_lat.value(),
            "longitude": ui.input_lon.value(),
            "altitude_m": ui.input_alt.value(),
            "reserve_id": ui.input_reserve.currentData(),
            "reserve_name": ui.input_reserve.currentText(),
            "description": None,
        }
        errors = services.validate_point(point)
        if errors:
            show_validation(self, errors, self.point_fields())
            return
        show_validation_reset(self.point_fields())
        self._new_points.append(point)
        self._dirty = True
        ui.input_point_name.clear()
        ui.input_lat.setValue(0)
        ui.input_lon.setValue(0)
        ui.input_alt.setValue(0)
        ui.input_reserve.setCurrentIndex(0)
        self.render_points()

    @guarded
    def save(self) -> None:
        ui = self.ui
        if ui.input_point_name.text().strip():
            warn(self, "Данные точки заполнены, но точка не добавлена. "
                       "Нажмите «+ Добавить точку» или очистите поле названия.")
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
        services.save_route(get_session(), self.route_id, data, self._new_points)
        self._dirty = False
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
        ui.lbl_modal_title.setText(f"Отзыв о маршруте «{route_name}»")
        ui.input_rating.setCurrentIndex(4)
        if existing:
            ui.input_rating.setCurrentIndex(int(existing["rating"]) - 1)
            ui.input_review.setPlainText(existing["review_text"])
            ui.btn_publish.setText("Сохранить изменения")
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
        info(self, "Отзыв изменён" if changed else "Отзыв опубликован")
        self.close()


class TourListWindow(ListWindow):
    TAB_INDEX = 1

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
        self.on_select()
        self.reload()

    def reload(self) -> None:
        self.load(TourRepo.list, self.show_tours, self.ui.searchInput.text().strip())

    def show_tours(self, tours: list[dict]) -> None:
        ui = self.ui
        self._tours = {t["id"]: t for t in tours}
        if not tours:
            searching = bool(ui.searchInput.text().strip())
            ui.lblEmptyTitle.setText("Ничего не найдено" if searching else "Туров пока нет")
            ui.lblEmptySub.setText(
                "Измените запрос" if searching else "Создайте тур кнопкой «+ Новый тур»"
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
                table_item(t["status"]),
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
            ui.lbl_selected_title.setText(tour["name"])
            ui.lbl_selected_desc.setText(
                f"Маршрутов: {tour['route_count']} · Организатор: {tour['organizer']}"
            )
        else:
            ui.lbl_selected_title.setText("Выбранный тур")
            ui.lbl_selected_desc.setText("Выберите тур в списке")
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
        ui.lbl_form_title.setText("Редактирование тура" if tour_id else "Планирование тура")
        ui.name_chart.setText("Редактирование тура" if tour_id else "Планирование тура")
        ui.listRoutes.clear()
        for edit in (ui.dateStart, ui.dateEnd):
            edit.setCalendarPopup(True)
            edit.setDisplayFormat("dd.MM.yyyy")
            edit.setDate(QDate.currentDate())
        ui.comboStatus.clear()
        for status in TourRepo.statuses():
            ui.comboStatus.addItem(status["name"], status["id"])
        selected: set[int] = {preselect_route_id} if preselect_route_id else set()
        routes = RouteRepo.list()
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
            title = f"{route['name']} · {route['route_type']} · {fmt_num(route['distance_km'])} км"
            if route["is_deleted"]:
                title += " (удалён)"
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
        services.save_tour(get_session(), self.tour_id, ui.inputName.text(), start, end,
                           status_id, route_ids)
        self.close()


class TourCardWindow(BaseWindow):
    def __init__(self, tour_id: int) -> None:
        super().__init__(Ui_TourCard, nested=True)
        self.tour_id = tour_id
        self._tour: Optional[dict] = None
        self._statuses: list[dict] = []
        ui = self.ui
        setup_table(ui.routesTable, stretch=0)
        ui.routesTable.horizontalHeaderItem(4).setText("Регион")
        ui.btn_back.clicked.connect(self.close)
        ui.btn_change_status.clicked.connect(self.change_status)
        ui.btn_edit.clicked.connect(self.edit_tour)
        ui.btn_cancel_tour.clicked.connect(self.cancel_tour)
        ui.routesTable.cellDoubleClicked.connect(self.open_route)
        for button in (ui.btn_change_status, ui.btn_edit, ui.btn_cancel_tour):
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
        if error is not None or not data or data["tour"] is None:
            fail(self, error_text(error) if error else "Тур не найден")
            self.close()
            return
        ui = self.ui
        tour, routes = data["tour"], data["routes"]
        self._tour, self._statuses = tour, data["statuses"]
        ui.lbl_toolbar_title.setText(tour["name"])
        ui.lbl_main_title.setText(tour["name"])
        ui.lbl_meta.setText(
            f"{fmt_date(tour['start_date'])} — {fmt_date(tour['end_date'])} · "
            f"Организатор: {tour['organizer']}"
        )
        ui.lbl_status_badge.setText(tour["status"])
        ui.lbl_stat_start_value.setText(fmt_date(tour["start_date"]))
        ui.lbl_stat_end_value.setText(fmt_date(tour["end_date"]))
        ui.lbl_stat_org_value.setText(tour["organizer"])
        ui.lbl_stat_count_value.setText(str(len(routes)))
        distance = sum(float(r["distance_km"]) for r in routes)
        duration = sum(float(r["duration_h"]) for r in routes)
        ui.lbl_desc_text.setText(
            f"Маршрутов в туре: {len(routes)}. Общая протяжённость: {fmt_num(distance)} км, "
            f"суммарное время в пути: {fmt_num(duration)} ч."
            if routes else "В туре нет маршрутов."
        )
        fill_table(ui.routesTable, [
            [
                table_item(r["name"] + (" (удалён)" if r["is_deleted"] else ""), row_id=r["id"]),
                table_item(r["route_type"]),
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

    @guarded
    def change_status(self) -> None:
        names = [s["name"] for s in self._statuses]
        current = names.index(self._tour["status"]) if self._tour["status"] in names else 0
        picked = choose(self, "Статус тура", "Новый статус:", names, current)
        if picked is None or picked == self._tour["status"]:
            return
        status_id = next(s["id"] for s in self._statuses if s["name"] == picked)
        services.change_tour_status(get_session(), self._tour, status_id, picked)
        self.reload()

    @guarded
    def cancel_tour(self) -> None:
        cancelled = next(
            (s for s in self._statuses if s["name"] == services.TOUR_STATUS_CANCELLED), None
        )
        if cancelled is None:
            raise ServiceError("Статус «Отменён» не найден в справочнике")
        if confirm(self, f"Отменить тур «{self._tour['name']}»?", "Отмена тура",
                   yes="Отменить тур", no="Назад"):
            services.change_tour_status(get_session(), self._tour, cancelled["id"], cancelled["name"])
            self.reload()

    @guarded
    def edit_tour(self) -> None:
        self.open_child(CreateTourWindow(tour_id=self.tour_id))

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


def safe_file_name(name: str) -> str:
    return re.sub(r'[\\/:*?"<>|]', "_", name).strip() or "export"


class ImportWindow(ModeBarMixin, BaseWindow):
    TAB_INDEX = 2
    MODE = "import"
    DATASET_KEYS = [None, "routes", "points", "reserves"]
    EXTENSIONS = {".csv", ".xlsx", ".xlsm", ".json"}

    def __init__(self) -> None:
        super().__init__(Ui_Import)
        ui = self.ui
        self._path: Optional[str] = None
        self.setup_mode_bar()
        ui.comboType.setItemText(0, "Определить по файлу")
        setup_table(ui.errorTable, stretch=2)
        ui.errorTable.hide()
        set_banner(ui, "success", None)
        set_banner(ui, "error", None)
        ui.btn_import.setEnabled(False)
        ui.dropArea.setCursor(Qt.CursorShape.PointingHandCursor)
        ui.dropArea.installEventFilter(self)
        self.setAcceptDrops(True)
        ui.btn_import.clicked.connect(self.start_import)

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
            self, "Выберите файл для импорта", "", "Данные (*.csv *.xlsx *.json);;Все файлы (*)"
        )
        if path:
            self.set_file(path)

    def set_file(self, path: str) -> None:
        if Path(path).suffix.lower() not in self.EXTENSIONS:
            warn(self, "Поддерживаются файлы CSV, Excel (.xlsx) и JSON", "Неверный формат файла")
            return
        ui = self.ui
        self._path = path
        ui.lbl_drop_main.setText(Path(path).name)
        ui.lbl_drop_sub.setText("Нажмите, чтобы выбрать другой файл")
        ui.btn_import.setEnabled(True)
        set_banner(ui, "success", None)
        set_banner(ui, "error", None)
        ui.errorTable.hide()

    @guarded
    def start_import(self) -> None:
        if not self._path:
            warn(self, "Сначала выберите файл")
            return
        ui = self.ui
        dataset = self.DATASET_KEYS[ui.comboType.currentIndex()]
        ui.btn_import.setEnabled(False)
        ui.btn_import.setText("Импорт…")
        set_banner(ui, "success", None)
        set_banner(ui, "error", None)
        ui.errorTable.hide()
        run_async(services.import_data, self.imported, get_session(), self._path, dataset)

    def imported(self, result: Optional[services.ImportResult], error: Optional[Exception]) -> None:
        ui = self.ui
        ui.btn_import.setEnabled(True)
        ui.btn_import.setText("Импортировать")
        if error is not None or result is None:
            set_banner(ui, "error", error_text(error) if error else "Не удалось выполнить импорт")
            return
        if result.ok:
            set_banner(ui, "success", f"{DATASETS[result.dataset]['title']}: {result.summary()}")
            return
        line, column, reason = result.errors[0]
        where = f"Строка {line}, поле «{column}»" if line else "Импорт"
        set_banner(
            ui, "error",
            f"{where}: {reason}. Ошибок: {len(result.errors)}. Данные не импортированы.",
        )
        fill_table(ui.errorTable, [
            [table_item(str(line_no) if line_no else "—"), table_item(column), table_item(reason)]
            for line_no, column, reason in result.errors
        ])
        ui.errorTable.show()


class ExportWindow(ModeBarMixin, BaseWindow):
    TAB_INDEX = 2
    MODE = "export"
    DATASET_KEYS = [None, "routes", "points", "reserves"]

    def __init__(self) -> None:
        super().__init__(Ui_Export)
        ui = self.ui
        self._checks = [ui.chkCol1, ui.chkCol2, ui.chkCol3, ui.chkCol4, ui.chkCol5, ui.chkCol6]
        self.setup_mode_bar()
        ui.comboDataset.setItemText(0, "Все данные (маршруты, точки, заповедники)")
        ui.comboDataset.setCurrentIndex(1)
        ui.comboFormat.clear()
        ui.comboFormat.addItems(EXPORT_FORMATS)
        set_banner(ui, "success", None)
        set_banner(ui, "error", None)
        ui.comboDataset.currentIndexChanged.connect(self.dataset_changed)
        ui.comboFormat.currentIndexChanged.connect(self.format_changed)
        ui.btn_browse.clicked.connect(self.browse)
        ui.btn_export.clicked.connect(self.start_export)
        self.dataset_changed()

    def dataset_key(self) -> Optional[str]:
        return self.DATASET_KEYS[self.ui.comboDataset.currentIndex()]

    def dataset_changed(self, *_args: Any) -> None:
        key = self.dataset_key()
        columns = DATASETS[key]["columns"] if key else []
        self.ui.columnsFrame.setVisible(key is not None)
        self.ui.lbl_columns.setVisible(key is not None)
        for index, check in enumerate(self._checks):
            check.setVisible(index < len(columns))
            if index < len(columns):
                check.setText(columns[index][1])
                check.setChecked(True)

    def format_changed(self, *_args: Any) -> None:
        path = self.ui.inputPath.text().strip()
        if path:
            self.ui.inputPath.setText(self.with_extension(path))

    def with_extension(self, path: str) -> str:
        extension = FORMAT_EXTENSIONS[self.ui.comboFormat.currentText()]
        target = Path(path)
        if target.suffix.lower() in set(FORMAT_EXTENSIONS.values()):
            return str(target.with_suffix(extension))
        return path + extension

    def browse(self) -> None:
        fmt = self.ui.comboFormat.currentText()
        key = self.dataset_key() or "all"
        extension = FORMAT_EXTENSIONS[fmt]
        path, _ = QFileDialog.getSaveFileName(
            self, "Сохранить файл", f"export_{key}{extension}", f"{fmt} (*{extension})"
        )
        if path:
            self.ui.inputPath.setText(self.with_extension(path))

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
            self, f"Файл «{Path(path).name}» уже существует. Заменить его?", "Файл существует",
            yes="Заменить", no="Отмена",
        ):
            return
        mark_invalid(ui.inputPath, False)
        key = self.dataset_key()
        columns = None
        if key:
            spec = DATASETS[key]["columns"]
            columns = [name for (name, _t), check in zip(spec, self._checks) if check.isChecked()]
            if not columns:
                warn(self, "Выберите хотя бы одну колонку")
                return
        ui.btn_export.setEnabled(False)
        run_async(services.export_data, self.exported, get_session(), key, columns,
                  ui.comboFormat.currentText(), path)

    def exported(self, written: Optional[list], error: Optional[Exception]) -> None:
        self.ui.btn_export.setEnabled(True)
        if error is not None:
            set_banner(self.ui, "error", error_text(error))
            return
        names = ", ".join(Path(p).name for p in written)
        set_banner(self.ui, "success", f"Файл сохранён: {names}")


class GpxExportWindow(ModeBarMixin, BaseWindow):
    TAB_INDEX = 2
    MODE = "gpx"

    def __init__(self, route_id: Optional[int] = None, embedded: bool = False) -> None:
        super().__init__(Ui_Gpx, nested=embedded)
        ui = self.ui
        self._embedded = embedded
        self._points: list[dict] = []
        self._routes: dict[int, dict] = {}
        if embedded:
            ui.modeBar.hide()
        else:
            self.setup_mode_bar()
        ui.chkWaypoints.setChecked(True)
        ui.chkElevations.setChecked(True)
        set_banner(ui, "success", None)
        set_banner(ui, "error", None)
        ui.lbl_error_hint.hide()
        routes = RouteRepo.list()
        self._routes = {r["id"]: r for r in routes}
        ui.comboRoute.clear()
        for route in routes:
            ui.comboRoute.addItem(route["name"], route["id"])
        if route_id is not None:
            ui.comboRoute.setCurrentIndex(max(ui.comboRoute.findData(route_id), 0))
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
            ui.lbl_error_hint.setText("Нет маршрутов для экспорта")
            ui.lbl_error_hint.show()
            ui.btn_export.setEnabled(False)
            return
        self._points = RouteRepo.get_points(route_id)
        ui.lbl_error_hint.setText("Без точек маршрута экспорт невозможен")
        ui.lbl_error_hint.setVisible(not self._points)
        ui.btn_export.setEnabled(bool(self._points))

    def browse(self) -> None:
        name = safe_file_name(self.ui.comboRoute.currentText())
        path, _ = QFileDialog.getSaveFileName(self, "Сохранить GPX", f"{name}.gpx", "GPX (*.gpx)")
        if path:
            self.ui.inputPath.setText(path if path.lower().endswith(".gpx") else path + ".gpx")

    def cancel(self) -> None:
        if self._embedded:
            self.close()
        else:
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
            self, f"Файл «{Path(path).name}» уже существует. Заменить его?", "Файл существует",
            yes="Заменить", no="Отмена",
        ):
            return
        route = self._routes.get(ui.comboRoute.currentData())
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
            self, f"{error}.\nВыбрать другое место для сохранения?", "Не удалось сохранить файл",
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

    def __init__(self) -> None:
        super().__init__(Ui_Sync)
        ui = self.ui
        self._status = "Готово к синхронизации" if api.is_online() else "Нет соединения"
        for check, _service in SERVICE_BY_CHECK:
            getattr(ui, check).setChecked(True)
        setup_table(ui.tableQueue, stretch=1)
        ui.btn_sync.clicked.connect(self.start_sync)
        self.show_status()
        self.reload()

    def apply_network(self, online: bool) -> None:
        super().apply_network(online)
        if hasattr(self, "_status"):
            self._status = "Готово к синхронизации" if online else "Нет соединения"
            self.show_status()

    def show_status(self) -> None:
        last = api.get_setting("last_sync", "—")
        self.ui.lbl_status.setText(
            '<html><head/><body><p><span style="color:#6B6560;">Статус:</span> '
            f'<span style="color:#2C2A26;">{html.escape(self._status)}</span><br/>'
            f'<span style="color:{GREY}; font-size:11px;">Последняя синхронизация: '
            f"{html.escape(last)}</span></p></body></html>"
        )

    def reload(self) -> None:
        self.load(api.queue_list, self.show_queue)

    def show_queue(self, items: list[dict]) -> None:
        if not items:
            self.ui.lblEmptyTitle.setText("Очередь пуста")
            self.ui.lblEmptySub.setText("Нет запросов, ожидающих выполнения")
            fill_table(self.ui.tableQueue, [])
            self.set_state(STATE_EMPTY)
            return
        rows = []
        for item in items:
            status = item["status"]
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
        self._status = "Выполняется синхронизация…"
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
            self._status = error_text(error)
        elif results is None:
            self._status = "Нет соединения — запросы остаются в очереди"
        elif not results:
            self._status = "Нет запросов для выбранных типов данных"
        else:
            done = sum(1 for r in results if r["status"] == api.STATUS_DONE)
            self._status = f"Выполнено {done} из {len(results)}"
        self.show_status()
        self.reload()


class UsersWindow(ListWindow):
    TAB_INDEX = 4

    def __init__(self) -> None:
        super().__init__(Ui_Users)
        ui = self.ui
        self._users: dict[int, dict] = {}
        setup_table(ui.userTable, sortable=True, stretch=1)
        ui.btn_change_role.clicked.connect(self.change_role)
        ui.btn_block.clicked.connect(self.toggle_block)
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
            ui.lblEmptyTitle.setText("Ничего не найдено")
            ui.lblEmptySub.setText("Измените запрос")
            fill_table(ui.userTable, [])
            self.on_select()
            self.set_state(STATE_EMPTY)
            return
        fill_table(ui.userTable, [
            [
                table_item(u["login"], row_id=u["id"]),
                table_item(u["name"]),
                table_item(u["role"]),
                table_item("Заблокирован" if u["is_blocked"] else "Активен"),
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
            ui.lbl_selected_title.setText(user["login"])
            status = "заблокирован" if user["is_blocked"] else "активен"
            ui.lbl_selected_desc.setText(f"Роль: {user['role']} · Статус: {status}")
            ui.btn_block.setText("Разблокировать" if user["is_blocked"] else "Заблокировать")
        else:
            ui.lbl_selected_title.setText("Выбранный пользователь")
            ui.lbl_selected_desc.setText("Выберите пользователя в списке")
            ui.btn_block.setText("Заблокировать")
        ui.btn_change_role.setEnabled(user is not None)
        ui.btn_block.setEnabled(user is not None)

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
        self.reload()

    @guarded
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
            self.reload()


class AuditWindow(ListWindow):
    TAB_INDEX = 5

    def __init__(self) -> None:
        super().__init__(Ui_Audit)
        ui = self.ui
        self._rows: list[dict] = []
        self._filters_loaded = False
        setup_table(ui.auditTable, stretch=5)
        today = QDate.currentDate()
        for edit, value in ((ui.dateFrom, today.addDays(-180)), (ui.dateTo, today)):
            edit.setCalendarPopup(True)
            edit.setDisplayFormat("dd.MM.yyyy")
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
            ui.lblEmptyTitle.setText("Записей не найдено")
            ui.lblEmptySub.setText("Измените период или фильтры")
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
        path, _ = QFileDialog.getSaveFileName(
            self, "Сохранить журнал аудита", "audit_log.csv", "CSV (*.csv)"
        )
        if not path:
            return
        services.export_audit(get_session(), self._rows, path)
        info(self, f"Записей сохранено: {len(self._rows)}")


class SettingsWindow(BaseWindow):
    TAB_INDEX = 6

    def __init__(self) -> None:
        super().__init__(Ui_Settings)
        ui = self.ui
        ui.input_api_key.setEchoMode(QLineEdit.EchoMode.Password)
        ui.input_ttl.setRange(60, 30 * 24 * 3600)
        ui.input_ttl.setSuffix(" с")
        ui.input_timeout.setRange(1, 60)
        ui.input_timeout.setSuffix(" с")
        ui.input_api_key.setText(api.get_openweather_key())
        ui.input_osm.setText(api.get_overpass_url())
        ui.input_ttl.setValue(api.get_cache_ttl())
        ui.input_timeout.setValue(api.get_timeout())
        ui.btn_save_cache.clicked.connect(self.save_cache)
        ui.btn_clear_cache.clicked.connect(self.clear_cache)
        ui.btn_save_api.clicked.connect(self.save_api)
        ui.btn_check_conn.clicked.connect(self.check_connection)
        self.show_stats()

    def show_stats(self) -> None:
        stats = api.cache_stats()
        self.ui.statsValue.setText(
            f"Записей: {stats['total']} (актуальных: {stats['valid']}) · "
            f"Размер: {stats['size_bytes'] / 1024:.1f} КБ"
        )

    @guarded
    def save_cache(self) -> None:
        api.set_cache_ttl(self.ui.input_ttl.value())
        services.log_settings_change(get_session(), f"TTL кеша: {self.ui.input_ttl.value()} с")
        info(self, "Время жизни кеша сохранено")

    @guarded
    def clear_cache(self) -> None:
        if not confirm(self, "Удалить все записи локального кеша API?", "Очистка кеша"):
            return
        removed = api.cache_clear()
        services.log_settings_change(get_session(), f"Очистка кеша: {removed} записей")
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
        services.log_settings_change(get_session(), "Параметры API")
        info(self, "Параметры API сохранены")

    @guarded
    def check_connection(self) -> None:
        ui = self.ui
        ui.btn_check_conn.setEnabled(False)
        ui.btn_check_conn.setText("Проверка…")
        key, url, timeout = ui.input_api_key.text().strip(), ui.input_osm.text().strip(), ui.input_timeout.value()
        run_async(self.run_checks, self.checks_done, key, url, timeout)

    @staticmethod
    def run_checks(key: str, url: str, timeout: int) -> list:
        api.set_openweather_key(key)
        if url:
            api.set_overpass_url(url)
        api.set_timeout(timeout)
        return [(name, *api.test_connection(name)) for name in api.SERVICES]

    def checks_done(self, results: Optional[list], error: Optional[Exception]) -> None:
        self.ui.btn_check_conn.setEnabled(True)
        self.ui.btn_check_conn.setText("Проверить соединение")
        if error is not None:
            fail(self, error_text(error))
            return
        lines = [f"{'✓' if ok else '✗'} {name}: {message}" for name, ok, message in results]
        info(self, "\n".join(lines), "Проверка соединения")


class AutoSync(QObject):
    """Выполняет очередь синхронизации при появлении соединения."""

    def __init__(self) -> None:
        super().__init__()
        network().changed.connect(self.on_changed)

    def on_changed(self, online: bool) -> None:
        if online:
            run_async(api.process_queue, self.done)

    def done(self, _result: Any, _error: Optional[Exception]) -> None:
        pass


BaseWindow.tab_windows = {
    0: RouteDirectoryWindow, 1: TourListWindow, 2: ImportWindow, 3: SyncWindow,
    4: UsersWindow, 5: AuditWindow, 6: SettingsWindow,
}


_login_window: Optional[LoginWindow] = None


def show_login() -> LoginWindow:
    global _login_window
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
    show_login()


BaseWindow.logout_handler = logout


def setup_logging() -> None:
    log_path = BASE_DIR / "data" / "app.log"
    log_path.parent.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(
        filename=str(log_path), level=logging.INFO, encoding="utf-8",
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )


def excepthook(exc_type, exc, tb) -> None:
    log.error("Необработанное исключение", exc_info=(exc_type, exc, tb))
    if QApplication.instance() is not None:
        QMessageBox.critical(
            None, "Непредвиденная ошибка",
            f"Произошла непредвиденная ошибка:\n{exc}\n\nПодробности записаны в data/app.log.",
        )


def main() -> int:
    setup_logging()
    app = QApplication(sys.argv)
    app.setApplicationName("Легенды Пармы")
    translator = QTranslator(app)
    if translator.load("qtbase_ru", QLibraryInfo.path(QLibraryInfo.LibraryPath.TranslationsPath)):
        app.installTranslator(translator)
    sys.excepthook = excepthook

    init_sqlite()
    while True:
        ok, message = check_mysql_connection()
        if ok:
            break
        if not confirm(
            None, f"Не удалось подключиться к базе данных MySQL.\n\n{message}",
            "Нет соединения с базой данных", yes="Повторить", no="Выйти",
        ):
            return 1
    try:
        services.purge_trash()
    except DatabaseError:
        log.exception("Не удалось очистить корзину")

    network()
    auto_sync = AutoSync()
    run_async(api.probe_online, lambda _result, _error: None)
    show_login()
    code = app.exec()
    del auto_sync
    return code


if __name__ == "__main__":
    sys.exit(main())
