"""Матричная проверка одного варианта: роли (гость, пользователь, администратор) × операции.

Запускается через qa/run_matrix.py, который задаёт переменные окружения варианта и отдельную базу legends_qa.
Ожидаемый отказ доступа или ошибка проверки данных считаются успешной проверкой.
Любое другое исключение — ошибка проверки. Результат пишется в JSON (--out).
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import shutil
import sys
import tempfile
import time
import traceback
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

RESULTS: list[dict] = []


def run_check(name: str, role: str, fn) -> None:
    """Выполняет проверку; исключение фиксируется как ошибка, цикл продолжается."""
    started = time.time()
    try:
        fn()
        RESULTS.append({"check": name, "role": role, "ok": True, "detail": ""})
    except AssertionError as exc:
        RESULTS.append({"check": name, "role": role, "ok": False, "detail": f"AssertionError: {exc}"})
    except Exception as exc:  # noqa: BLE001 — любой сбой фиксируем как результат проверки
        RESULTS.append({"check": name, "role": role, "ok": False,
                        "detail": f"{type(exc).__name__}: {exc} | {traceback.format_exc(limit=2)}"})
    RESULTS[-1]["sec"] = round(time.time() - started, 3)


def expect_denied(fn, *types) -> None:
    """Операция обязана отказать с одним из типов types."""
    try:
        fn()
    except Exception as exc:  # noqa: BLE001
        if isinstance(exc, types):
            return
        raise AssertionError(f"ожидался отказ {types}, получено {type(exc).__name__}: {exc}") from exc
    raise AssertionError("ожидался отказ, операция выполнена")


def scalar(cur) -> int:
    """Первое значение строки: курсор приложения отдаёт словари, поэтому берём по порядку значений."""
    row = cur.fetchone()
    return int(next(iter(row.values())) if isinstance(row, dict) else row[0])


def setup_database(schema: Path, dbname: str) -> None:
    """Создаёт тестовую базу из schema.sql драйвером Python (внешний клиент mysql не нужен)."""
    import mysql.connector
    from sqlsplit import split_sql_statements

    sql = schema.read_text(encoding="utf-8").replace("legends_parma", dbname)
    conn = mysql.connector.connect(host="127.0.0.1", port=3306, user="root",
                                   password=os.environ.get("LP_DB_PASSWORD", ""), use_pure=True)
    try:
        cur = conn.cursor()
        cur.execute(f"DROP DATABASE IF EXISTS `{dbname}`")
        for statement in split_sql_statements(sql):
            if statement.strip():
                cur.execute(statement)
        cur.close()
        conn.commit()
    finally:
        conn.close()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--round", default="0")
    ap.add_argument("--lang", default="ru")
    args = ap.parse_args()

    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    setup_database(ROOT / "database" / "schema.sql", os.environ["LP_DB_NAME"])   # база пересоздаётся

    from PySide6.QtWidgets import QApplication

    app = QApplication(sys.argv)
    import api
    import backups
    import config
    import localization
    import main as M
    import security
    import services
    from connection import ReserveRepo, RouteRepo, TourRepo, mysql_cursor

    localization.set_language(app, args.lang, persist=False)
    M.init_sqlite()

    with mysql_cursor() as cur:
        cur.execute("SELECT COUNT(*) AS c FROM reserve")
        if scalar(cur) == 0:
            cur.execute("INSERT INTO reserve (name, description, region) VALUES (%s, %s, %s)",
                        ("QA заповедник «Тестовый»", "Заповедник для проверки матрицы", services.REGIONS[0]))
    tag = f"r{args.round}"
    password = "Passw0rd!"
    for login, name in ((f"qa_user_{tag}", "QA пользователь"), (f"qa_user2_{tag}", "QA пользователь 2"),
                        (f"qa_admin_{tag}", "QA администратор"), (f"qa_tmp_{tag}", "QA временный")):
        services.register_user(login, name, password, password)
    with mysql_cursor() as cur:
        cur.execute("UPDATE user_account SET role = 'Администратор' WHERE login = %s", (f"qa_admin_{tag}",))

    def uid(login: str) -> int:
        with mysql_cursor() as cur:
            cur.execute("SELECT id FROM user_account WHERE login = %s", (login,))
            return scalar(cur)

    def session(login: str, role: str) -> services.Session:
        return services.Session(user_id=uid(login), login=login, name=login, role=role)

    G = services.guest_session()
    U1 = session(f"qa_user_{tag}", services.ROLE_USER)
    U2 = session(f"qa_user2_{tag}", services.ROLE_USER)
    A = session(f"qa_admin_{tag}", services.ROLE_ADMIN)
    reserves = ReserveRepo.list_all()
    assert reserves, "в схеме нет заповедников"
    reserve_id = int(reserves[0]["id"])
    region = services.REGIONS[0]
    statuses = {s["name"]: int(s["id"]) for s in TourRepo.statuses()}
    for needed in (services.TOUR_STATUS_PLANNED, services.TOUR_STATUS_IN_PROGRESS, services.TOUR_STATUS_COMPLETED):
        assert needed in statuses, statuses

    def route_data(name: str, distance: float = 5.5) -> dict:
        return {"name": name, "description": "Проверка матрицы", "route_type": "Пеший",
                "distance_km": distance, "duration_h": 2.0, "region": region}

    def point(name: str) -> dict:
        return {"name": name, "latitude": 62.5, "longitude": 54.2, "altitude_m": 120,
                "reserve_id": reserve_id, "description": ""}

    made: dict[str, int] = {}
    denied = (services.PermissionDenied, services.ServiceError)

    # ===== 1. Вход и регистрация =====
    def t_guest_browse():
        page = RouteRepo.catalog(page=0, page_size=10)
        assert "total" in page, page

    def t_register_duplicate():
        try:
            services.register_user(f"qa_user_{tag}", "Дубль", password, password)
        except services.ServiceError:
            return
        raise AssertionError("повторная регистрация логина не отклонена")

    def t_register_weak_password():
        try:
            services.register_user(f"qa_weak_{tag}", "Слабый", "123", "123")
        except services.ServiceError:
            return
        raise AssertionError("слабый пароль принят")

    def t_wrong_password():
        expect_denied(lambda: services.authenticate(f"qa_user_{tag}", "неверный"), *denied)

    def t_user_login_challenge():
        challenge = services.authenticate(f"qa_user_{tag}", password)
        assert challenge.session.login == f"qa_user_{tag}"

    def t_admin_no_remember():
        # Сохранение может записать логин, но автоматический вход обязан отвергнуть администратора
        # и очистить сохранённые данные (см. services.remembered_user_login).
        services.remember_credentials(f"qa_admin_{tag}", password)
        assert services.remembered_user_login() is None, "администратор вошёл автоматически по «Запомнить меня»"
        assert services.remembered_credentials()[0] == "", "сохранённые данные администратора не очищены"

    run_check("гость: каталог открывается", "guest", t_guest_browse)
    run_check("регистрация: повтор логина отклонён", "guest", t_register_duplicate)
    run_check("регистрация: слабый пароль отклонён", "guest", t_register_weak_password)
    run_check("вход: неверный пароль отклонён", "guest", t_wrong_password)
    run_check("вход: пользователь доходит до проверки кода", "user", t_user_login_challenge)
    run_check("«Запомнить меня» не сохраняет администратора", "admin", t_admin_no_remember)

    # ===== 2. Каталог: комбинации фильтров и страниц =====
    def catalog_matrix(sess_role_show_deleted: bool):
        def inner():
            for search in ("", "Тропа", "нет-такого-слова"):
                for rtype in ("", "Пеший", "Водный"):
                    for show_deleted in ((False, True) if sess_role_show_deleted else (False,)):
                        for page_size in (10, 100):
                            p0 = RouteRepo.catalog(search=search, route_type=rtype, region="",
                                                   show_deleted=show_deleted, page=0, page_size=page_size)
                            brief = RouteRepo.list_brief(search=search, route_type=rtype, region="",
                                                         show_deleted=show_deleted)
                            assert p0["total"] == len(brief), (search, rtype, show_deleted, p0["total"], len(brief))
                            assert len(p0["routes"]) <= page_size
                            if p0["total"] > page_size:
                                p1 = RouteRepo.catalog(search=search, route_type=rtype, region="",
                                                       show_deleted=show_deleted, page=1, page_size=page_size)
                                assert not {r["id"] for r in p0["routes"]} & {r["id"] for r in p1["routes"]}, "страницы пересекаются"
        return inner

    run_check("каталог: фильтры и страницы совпадают с полным списком", "guest", catalog_matrix(False))
    run_check("каталог: фильтры и страницы (пользователь)", "user", catalog_matrix(False))
    run_check("каталог: фильтры и страницы (администратор, с удалёнными)", "admin", catalog_matrix(True))

    # ===== 3. Маршруты =====
    def t_guest_cannot_create():
        expect_denied(lambda: services.save_route(G, None, route_data("Гость"), [point("П")]), *denied)

    def t_user_create():
        made["u1"] = services.save_route(U1, None, route_data(f"Тропа QA1 {tag}"), [point("Старт"), point("Финиш")])
        assert made["u1"], "маршрут не сохранён"

    def t_validation_errors():
        bad = route_data("")
        bad["distance_km"] = 0
        try:
            services.save_route(U1, None, bad, [point("П")])
        except services.ValidationError:
            return
        raise AssertionError("пустое название и нулевая длина приняты")

    def t_user_edit_own():
        services.save_route(U1, made["u1"], route_data(f"Тропа QA1 {tag} изм."), [point("Старт")])

    def t_user_edit_foreign_denied():
        expect_denied(lambda: services.save_route(U2, made["u1"], route_data("Чужой"), [point("П")]), *denied)

    def t_admin_edit_foreign():
        services.save_route(A, made["u1"], route_data(f"Тропа QA1 {tag} адм."), [point("Старт")])

    def t_delete_restore():
        route = RouteRepo.get(made["u1"])
        services.delete_route(U1, route)
        assert RouteRepo.get(made["u1"])["is_deleted"], "маршрут не помечен удалённым"
        expect_denied(lambda: services.restore_route(U1, RouteRepo.get(made["u1"])), *denied)
        services.restore_route(A, RouteRepo.get(made["u1"]))
        assert not RouteRepo.get(made["u1"])["is_deleted"], "маршрут не восстановлен администратором"

    def t_guest_delete_denied():
        expect_denied(lambda: services.delete_route(G, RouteRepo.get(made["u1"])), *denied)

    def t_export_gpx():
        route = RouteRepo.get(made["u1"])
        assert b"gpx" in services.build_gpx(route, [point("Старт")])

    run_check("гость: создание маршрута запрещено", "guest", t_guest_cannot_create)
    run_check("пользователь: создание маршрута", "user", t_user_create)
    run_check("пользователь: пустое название и нулевая длина отклонены", "user", t_validation_errors)
    run_check("пользователь: правка своего маршрута", "user", t_user_edit_own)
    run_check("пользователь: правка чужого маршрута запрещена", "user", t_user_edit_foreign_denied)
    run_check("администратор: правка чужого маршрута", "admin", t_admin_edit_foreign)
    run_check("пользователь: удаление и восстановление своего маршрута", "user", t_delete_restore)
    run_check("гость: удаление маршрута запрещено", "guest", t_guest_delete_denied)
    run_check("экспорт GPX собирается", "user", t_export_gpx)

    # ===== 4. Отзывы =====
    def t_review_user():
        services.save_review(U2, made["u1"], 5, "Отличный маршрут")
        services.save_review(U2, made["u1"], 4, "Изменил оценку")

    def t_review_guest_denied():
        expect_denied(lambda: services.save_review(G, made["u1"], 5, "Гость"), *denied)

    def t_review_bad_rating():
        try:
            services.save_review(U2, made["u1"], 9, "Оценка вне диапазона")
        except (services.ValidationError, services.ServiceError, ValueError):
            return
        raise AssertionError("оценка 9 принята")

    run_check("отзыв пользователя и повторный отзыв", "user", t_review_user)
    run_check("отзыв гостя запрещён", "guest", t_review_guest_denied)
    run_check("оценка вне диапазона отклонена", "user", t_review_bad_rating)

    # ===== 5. Туры =====
    today = dt.date.today()
    planned = statuses[services.TOUR_STATUS_PLANNED]

    def t_tour_create():
        made["t1"] = services.save_tour(U1, None, f"Тур QA {tag}", today, today + dt.timedelta(days=2),
                                        planned, [made["u1"]])
        assert made["t1"], "тур не сохранён"

    def t_tour_bad_dates():
        try:
            services.save_tour(U1, None, "Неверные даты", today, today - dt.timedelta(days=1), planned, [made["u1"]])
        except (services.ValidationError, services.ServiceError):
            return
        raise AssertionError("конец тура раньше начала принят")

    def t_tour_status_flow():
        services.change_tour_status(U1, TourRepo.get(made["t1"]), statuses[services.TOUR_STATUS_IN_PROGRESS],
                                    services.TOUR_STATUS_IN_PROGRESS)
        services.change_tour_status(U1, TourRepo.get(made["t1"]), statuses[services.TOUR_STATUS_COMPLETED],
                                    services.TOUR_STATUS_COMPLETED)
        try:
            services.change_tour_status(U1, TourRepo.get(made["t1"]), planned, services.TOUR_STATUS_PLANNED)
        except (services.ValidationError, services.ServiceError, services.PermissionDenied):
            return
        raise AssertionError("переход из «Завершён» в «Запланирован» принят")

    def t_tour_foreign_denied():
        expect_denied(lambda: services.save_tour(U2, made["t1"], "Чужой", today, today, planned, [made["u1"]]), *denied)

    def t_guest_tour_denied():
        expect_denied(lambda: services.save_tour(G, None, "Гость", today, today, planned, [made["u1"]]), *denied)

    def t_tour_delete_admin():
        services.delete_tour(A, TourRepo.get(made["t1"]))

    run_check("тур: создание пользователем", "user", t_tour_create)
    run_check("тур: конец раньше начала отклонён", "user", t_tour_bad_dates)
    run_check("тур: переходы статусов (допустимые и запрещённый)", "user", t_tour_status_flow)
    run_check("тур: чужой тур не редактируется", "user", t_tour_foreign_denied)
    run_check("тур: гость не создаёт тур", "guest", t_guest_tour_denied)
    run_check("тур: администратор удаляет тур", "admin", t_tour_delete_admin)

    # ===== 6. Пользователи (администрирование) =====
    tmp_login = f"qa_tmp_{tag}"
    tmp_user = {"id": uid(tmp_login), "login": tmp_login, "role": services.ROLE_USER, "is_blocked": False}

    def t_role_change_admin():
        services.change_user_role(A, tmp_user, services.ROLE_ADMIN)
        services.change_user_role(A, tmp_user, services.ROLE_USER)

    def t_role_change_user_denied():
        expect_denied(lambda: services.change_user_role(U1, tmp_user, services.ROLE_ADMIN), *denied)

    def t_block_unblock():
        services.set_user_blocked(A, tmp_user, True)
        try:
            services.authenticate(tmp_login, password)
        except services.ServiceError:
            pass
        else:
            raise AssertionError("заблокированный пользователь вошёл")
        services.set_user_blocked(A, tmp_user, False)
        services.authenticate(tmp_login, password)

    def t_block_by_user_denied():
        expect_denied(lambda: services.set_user_blocked(U1, tmp_user, True), *denied)

    def t_reset_password_admin():
        services.reset_user_password(A, tmp_user, "NewPassw0rd!")
        services.authenticate(tmp_login, "NewPassw0rd!")

    def t_delete_user_denied_for_user():
        expect_denied(lambda: services.delete_user(U1, tmp_user), *denied)

    def t_delete_user_admin():
        services.delete_user(A, tmp_user)
        with mysql_cursor() as cur:
            cur.execute("SELECT COUNT(*) FROM user_account WHERE login = %s", (tmp_login,))
            assert scalar(cur) == 0

    run_check("администратор меняет роль пользователя", "admin", t_role_change_admin)
    run_check("пользователь не меняет роли", "user", t_role_change_user_denied)
    run_check("блокировка: заблокированный не входит, после разблокировки входит", "admin", t_block_unblock)
    run_check("пользователь не блокирует других", "user", t_block_by_user_denied)
    run_check("администратор сбрасывает пароль", "admin", t_reset_password_admin)
    run_check("пользователь не удаляет пользователей", "user", t_delete_user_denied_for_user)
    run_check("администратор удаляет пользователя", "admin", t_delete_user_admin)

    # ===== 7. Импорт и экспорт =====
    def export_matrix(sess):
        def inner():
            cols = ["name", "route_type", "distance_km", "duration_h", "region"]
            for fmt, ext in (("CSV", "csv"), ("Excel", "xlsx")):
                out = Path(tempfile.mkdtemp(prefix="qa_exp_")) / f"out.{ext}"
                services.export_data(sess, "routes", cols, fmt, str(out))
                assert out.exists() and out.stat().st_size > 0, fmt
        return inner

    def t_export_guest_denied():
        expect_denied(lambda: services.export_data(G, "routes", ["name"], "CSV",
                                                   str(Path(tempfile.mkdtemp()) / "g.csv")), *denied)

    def import_matrix(sess, allowed: bool):
        def inner():
            tmp = Path(tempfile.mkdtemp(prefix="qa_imp_")) / "routes.csv"
            tmp.write_text("name,route_type,distance_km,duration_h,region\n"
                           f"Импорт QA {tag} 1,Пеший,3.5,1.5,{region}\n"
                           f"Импорт QA {tag} 2,Горный,7,3,{region}\n"
                           f",Пеший,3,1,{region}\n", encoding="utf-8")
            rows = services.read_import_file(str(tmp), "routes")
            assert len(rows) == 3, rows
            mapping = {c: c for c in ("name", "route_type", "distance_km", "duration_h", "region")}
            if not allowed:
                expect_denied(lambda: services.import_data(sess, str(tmp), "routes", mapping), *denied)
                return
            result = services.import_data(sess, str(tmp), "routes", mapping)
            assert result is not None
        return inner

    run_check("экспорт маршрутов CSV и Excel: пользователь", "user", export_matrix(U1))
    run_check("экспорт маршрутов CSV и Excel: администратор", "admin", export_matrix(A))
    run_check("экспорт: гость не выгружает", "guest", t_export_guest_denied)
    run_check("импорт маршрутов: пользователь (2 верных, 1 с ошибкой)", "user", import_matrix(U1, True))
    run_check("импорт маршрутов: гость не импортирует", "guest", import_matrix(G, False))

    # ===== 8. Отчёты =====
    def t_report_admin():
        out = Path(tempfile.mkdtemp(prefix="qa_rep_")) / "stat.pdf"
        services.generate_full_report(A, "statistical", str(out))
        assert out.exists() and out.stat().st_size > 1000

    def t_report_user():
        out = Path(tempfile.mkdtemp(prefix="qa_rep_")) / "u.pdf"
        services.generate_full_report(U1, "statistical", str(out))
        assert out.exists() and out.stat().st_size > 1000

    def t_report_guest_denied():
        expect_denied(lambda: services.generate_full_report(G, "statistical",
                                                            str(Path(tempfile.mkdtemp()) / "g.pdf")), *denied)

    run_check("отчёт PDF: администратор", "admin", t_report_admin)
    run_check("отчёт PDF: пользователь (экспорт с отчётом)", "user", t_report_user)
    run_check("отчёт PDF: гость не формирует", "guest", t_report_guest_denied)

    # ===== 9. Секреты, настройки, бэкапы =====
    def t_secrets_roundtrip():
        for value in ("простой", "Пароль с пробелами и символами !@#", "Юникод: Пармы — ✓", "x" * 500):
            assert security.unprotect_secret(security.protect_secret(value)) == value

    def t_secret_legacy_rejected():
        try:
            security.unprotect_secret("dpapi:v1:AAAA")
        except ValueError:
            return
        raise AssertionError("старый формат прочитан")

    def t_api_key_encrypted_at_rest():
        api.set_openweather_key("QA-KEY-123")
        from connection import get_setting
        raw = get_setting("openweather_key", "")
        assert str(raw).startswith("local:v1:"), raw
        assert api.get_openweather_key() == "QA-KEY-123"

    def t_settings_admin_only():
        expect_denied(lambda: services.require_admin(U1), *denied)
        services.require_admin(A)

    def backup_case(encrypt: bool):
        def inner():
            s = backups.load_settings()
            s.root = str(Path(tempfile.mkdtemp(prefix="qa_bkp_")))
            s.encrypt = encrypt
            s.verify_after = True
            s.schedule_enabled = False
            s.project_dir = str(ROOT)
            backups.save_settings(s)
            result = backups.make_backup("daily", s, "BackupPw1!" if encrypt else "")
            assert result.path.exists() and result.size > 0
            assert result.verify_ok in (True, None), result.verify_message
            assert result.path.name.endswith(".zip.enc") == encrypt, result.path.name
        return inner

    run_check("секреты: шифрование и расшифровка", "admin", t_secrets_roundtrip)
    run_check("секреты: старый формат отклоняется", "admin", t_secret_legacy_rejected)
    run_check("ключ OpenWeather хранится зашифрованным", "admin", t_api_key_encrypted_at_rest)
    run_check("настройки: только администратор", "admin", t_settings_admin_only)
    run_check("бэкап без шифрования + проверка восстановления", "admin", backup_case(False))
    run_check("бэкап зашифрованный + проверка восстановления", "admin", backup_case(True))

    # ===== 10. Окна интерфейса по ролям =====
    def open_window(name: str, factory, sess, role: str, must_deny: bool = False):
        def inner():
            services.set_session(sess)
            try:
                w = factory()
                w.show()
                app.processEvents()
                w.close()
                app.processEvents()
            except Exception as exc:  # noqa: BLE001
                if must_deny and isinstance(exc, services.PermissionDenied):
                    return
                raise
            assert not must_deny, "окно открылось там, где должен быть отказ"
        run_check(f"окно: {name}", role, inner)

    open_window("каталог (гость)", lambda: M.RouteDirectoryWindow(), G, "guest")
    open_window("каталог (пользователь)", lambda: M.RouteDirectoryWindow(), U1, "user")
    open_window("создание маршрута", lambda: M.CreateRouteWindow(), U1, "user")
    open_window("список туров", lambda: M.TourListWindow(), U1, "user")
    open_window("импорт", lambda: M.ImportWindow(), U1, "user")
    open_window("экспорт", lambda: M.ExportWindow(), U1, "user")
    open_window("синхронизация", lambda: M.SyncWindow(), U1, "user")
    open_window("настройки (администратор)", lambda: M.SettingsWindow(), A, "admin")
    open_window("настройки (пользователь): отказ", lambda: M.SettingsWindow(), U1, "user", must_deny=True)
    open_window("пользователи (администратор)", lambda: M.UsersWindow(), A, "admin")
    open_window("журнал аудита (администратор)", lambda: M.AuditWindow(), A, "admin")
    open_window("отчёты (администратор)", lambda: M.ReportWindow(), A, "admin")
    open_window("статистика (администратор)", lambda: M.AdminStatsDialog(None), A, "admin")
    open_window("журнал приложения (администратор)", lambda: M.LogViewerDialog(None), A, "admin")

    # ===== 11. Параметры CSV на уровне окна экспорта (значения не должны зависеть от языка подписей) =====
    def t_export_csv_options():
        services.set_session(U1)
        win = M.ExportWindow()
        try:
            win.ui.comboFormat.setCurrentText("CSV")
            win.csv_encoding.setCurrentIndex(2)   # Windows-1251 / cp1251
            win.csv_delimiter.setCurrentIndex(1)  # запятая
            win.save_export_template()
            saved = M.export_template_preferences(win.dataset_key())
            assert saved["encoding"] == "cp1251", saved
            assert saved["delimiter"] == ",", saved
            assert win.csv_encoding.currentData() == "cp1251" and win.csv_delimiter.currentData() == ","
        finally:
            win.close()

    # ===== 11. Платформенные ветки (через прямые классы platformdirs и мок) =====
    def t_platform_dirs():
        import config
        from platformdirs.macos import MacOS
        from platformdirs.unix import Unix
        from platformdirs.windows import Windows
        # Windows: папка берётся через WinAPI (get_win_folder), на Linux её подменяем значением из Windows.
        with mock.patch("platformdirs.windows.get_win_folder", lambda name: "C:\\Users\\qa\\AppData\\Local"):
            win = Windows(appname=config.APP_NAME, appauthor=False, roaming=False)
            assert win.user_data_dir.replace("/", "\\").endswith("AppData\\Local\\" + config.APP_NAME), win.user_data_dir
        for cls in (MacOS, Unix):
            p = cls(appname=config.APP_NAME, appauthor=False, roaming=False)
            assert config.APP_NAME in p.user_data_dir, (cls.__name__, p.user_data_dir)
            assert config.APP_NAME in p.user_config_dir, (cls.__name__, p.user_config_dir)
        assert config.user_data_dir().name == config.APP_NAME
        assert config.DATA_DIR == config.user_data_dir() / "data"
        assert str(config.SQLITE_PATH).startswith(str(config.DATA_DIR)), config.SQLITE_PATH
        assert not str(config.SQLITE_PATH).startswith(str(config.BASE_DIR / "data")) or config.BASE_DIR == config.user_data_dir()

    def t_schedule_branches():
        # Расписание внутри программы (backup_scheduler): одинаково на всех ОС, без schtasks и crontab.
        import datetime as dt
        import backup_scheduler as bs
        import backups as bk
        store = {}
        s = bk.BackupSettings(root=tempfile.mkdtemp(prefix="qa_root_"), project_dir=str(ROOT),
                              schedule_enabled=True, daily_time="22:30", weekly_day=0, monthly_day=1)
        now = dt.datetime(2026, 12, 10, 23, 0)
        assert bs.next_occurrence("daily", s, now) == dt.datetime(2026, 12, 11, 22, 30)
        assert bs.next_occurrence("weekly", s, now) == dt.datetime(2026, 12, 14, 22, 30)
        assert bs.next_occurrence("monthly", s, now) == dt.datetime(2027, 1, 1, 22, 30)
        with mock.patch.object(bs, "get_setting", lambda k, d="": store.get(k, d)), \
                mock.patch.object(bs, "set_setting", lambda k, v: store.__setitem__(k, v)), \
                mock.patch.object(bk, "load_settings", lambda: s), \
                mock.patch.object(bk, "make_backup") as make:
            bs.mark_schedule_started(now)
            assert bs.run_due(now) == [], "сразу после включения копия не создаётся"
            make.assert_not_called()
            later = dt.datetime(2026, 12, 11, 22, 31)
            fake = type("R", (), {"path": Path("daily.zip"), "verify_ok": None,
                                  "verify_message": "", "warnings": []})()
            make.return_value = fake
            done = bs.run_due(later)
            assert [k for k, ok, _ in done] == ["daily"], done
            assert bs.run_due(later) == [], "повторного запуска в тот же срок нет"

    # ===== 12. SQLite-кеш внешних сервисов: значение шифруется в файле, TTL работает =====
    def t_sqlite_cache():
        import sqlite3
        import config
        import api
        from connection import CacheRepo, init_sqlite
        init_sqlite()
        key = f"qa_{tag}_{time.time_ns()}"
        api.cache_put(key, "overpass", {"qa": "секретное значение кеша"}, ttl=3600)
        row = CacheRepo.get(key)
        assert row is not None and "секретное значение кеша" in row["response"], row
        raw = sqlite3.connect(str(config.SQLITE_PATH))
        try:
            stored = raw.execute("SELECT response FROM api_cache WHERE cache_key = ?", (key,)).fetchone()[0]
        finally:
            raw.close()
        assert "секретное значение кеша" not in stored, "кеш хранится открытым текстом"
        assert CacheRepo.get(key + "_missing") is None
        stale = f"{key}_stale"
        api.cache_put(stale, "overpass", {"x": 1}, ttl=-60)
        removed = CacheRepo.purge_expired(api._now_text())
        assert removed >= 1, removed
        assert CacheRepo.get(stale) is None
        CacheRepo.clear("overpass")

    # ===== 13. Миграции вверх с нуля и откат на scratch-базе (имя базы подменяется в копиях файлов) =====
    def t_migrations_roundtrip():
        import importlib.util
        import mysql.connector
        spec = importlib.util.spec_from_file_location("migrate_qa", ROOT / "database" / "migrate.py")
        mig = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mig)
        db = f"legends_qa_mig_{tag}"
        schema_db = f"legends_qa_schema_{tag}"
        host = dict(host=os.getenv("LP_DB_HOST", "127.0.0.1"), port=int(os.getenv("LP_DB_PORT", "3306")),
                    user=os.getenv("LP_DB_USER", "root"), password=os.getenv("LP_DB_PASSWORD", ""),
                    use_pure=True, autocommit=True)
        tmpdir = Path(tempfile.mkdtemp(prefix="qa_mig_"))
        conn = mysql.connector.connect(**host)
        cur = conn.cursor()
        try:
            def fresh(name):
                cur.execute(f"DROP DATABASE IF EXISTS {name}")

            def rewritten(path: Path) -> Path:
                target = tmpdir / path.name
                target.write_text(path.read_text(encoding="utf-8").replace("legends_parma", db), encoding="utf-8")
                return target

            def run_sql(path: Path) -> None:
                for stmt in mig.split_sql_statements(rewritten(path).read_text(encoding="utf-8")):
                    mig.run_statement(cur, stmt)

            def snapshot(name):
                cur.execute("SELECT TABLE_NAME, TABLE_TYPE FROM information_schema.TABLES WHERE TABLE_SCHEMA=%s "
                            "AND TABLE_NAME <> '_migrations' ORDER BY 1", (name,))
                tables = [tuple(r) for r in cur.fetchall()]
                cur.execute("SELECT TABLE_NAME, COLUMN_NAME, COLUMN_TYPE, IS_NULLABLE FROM information_schema.COLUMNS "
                            "WHERE TABLE_SCHEMA=%s AND TABLE_NAME <> '_migrations' ORDER BY TABLE_NAME, ORDINAL_POSITION",
                            (name,))
                columns = [tuple(r) for r in cur.fetchall()]
                cur.execute("SELECT TRIGGER_NAME, EVENT_OBJECT_TABLE, ACTION_TIMING, EVENT_MANIPULATION "
                            "FROM information_schema.TRIGGERS WHERE TRIGGER_SCHEMA=%s ORDER BY 1", (name,))
                triggers = [tuple(r) for r in cur.fetchall()]
                cur.execute("SELECT TABLE_NAME, INDEX_NAME, NON_UNIQUE, GROUP_CONCAT(COLUMN_NAME ORDER BY SEQ_IN_INDEX) "
                            "FROM information_schema.STATISTICS WHERE TABLE_SCHEMA=%s AND TABLE_NAME <> '_migrations' "
                            "GROUP BY TABLE_NAME, INDEX_NAME, NON_UNIQUE ORDER BY 1, 2", (name,))
                indexes = [tuple(r) for r in cur.fetchall()]
                return {"tables": tables, "columns": columns, "triggers": triggers, "indexes": indexes}

            # Эталон: schema.sql (состояние после всех миграций).
            fresh(schema_db)
            cur.execute(f"CREATE DATABASE {schema_db}")
            run_sql_text = (ROOT / "database" / "schema.sql").read_text(encoding="utf-8").replace("legends_parma", schema_db)
            for stmt in mig.split_sql_statements(run_sql_text):
                mig.run_statement(cur, stmt)
            reference = snapshot(schema_db)

            # Вверх с нуля: все миграции по порядку, каждая записывается в _migrations.
            fresh(db)
            files = mig.get_migration_files()
            assert len(files) >= 2, len(files)
            for m in files:
                copy = dict(m)
                copy["file"] = str(rewritten(Path(m["file"])))
                mig.apply_migration(conn, copy)
            cur.execute(f"USE {db}")
            cur.execute("SELECT version FROM _migrations ORDER BY version")
            applied = [r[0] for r in cur.fetchall()]
            assert applied == [m["version"] for m in files], applied
            up = snapshot(db)
            cur.execute(f"USE {db}")
            up_diff = {k: sorted(set(up[k]) ^ set(reference[k])) for k in up}
            assert not any(up_diff.values()), {k: v[:5] for k, v in up_diff.items() if v}

            # Откат в обратном порядке (кроме первой миграции: у неё файла отката нет по дизайну).
            for m in reversed(files):
                rb = Path(m["file"]).with_name(Path(m["file"]).stem + "_rollback.sql")
                if not rb.exists():
                    continue
                run_sql(rb)
                cur.execute(f"DELETE FROM {db}._migrations WHERE version = %s", (m["version"],))
            cur.execute("SELECT COUNT(*) FROM information_schema.TRIGGERS WHERE TRIGGER_SCHEMA=%s "
                        "AND TRIGGER_NAME LIKE 'trg_tour%%'", (db,))
            assert cur.fetchone()[0] == 0, "триггеры статусов туров не удалены откатом"

            # Повторный подъём: состояние снова совпадает с эталоном (миграция → откат → миграция).
            for m in files:
                copy = dict(m)
                copy["file"] = str(rewritten(Path(m["file"])))
                cur.execute(f"SELECT COUNT(*) FROM {db}._migrations WHERE version = %s", (m["version"],))
                if cur.fetchone()[0] == 0:
                    mig.apply_migration(conn, copy)
            again = snapshot(db)
            assert again == up, "после отката и повторного подъёма схема отличается"
        finally:
            for name in (db, schema_db):
                cur.execute(f"DROP DATABASE IF EXISTS {name}")
            cur.close()
            conn.close()
            shutil.rmtree(tmpdir, ignore_errors=True)

    def t_backup_target():
        import backups as bk
        target = bk.backup_target()
        db = config.DB_CONFIG
        assert target["host"] == db["host"] and target["database"] == db["database"], target

    run_check("бэкап: параметры дампа совпадают с приложением (драйвер Python, без внешних программ)",
              "admin", t_backup_target)
    run_check("экспорт CSV: кодировка и разделитель из окна (не зависят от языка)", "user", t_export_csv_options)
    run_check("платформы: каталоги данных для Windows, macOS и Linux", "admin", t_platform_dirs)
    run_check("расписание бэкапов внутри программы (без системного планировщика)", "admin", t_schedule_branches)
    run_check("кеш SQLite: значение шифруется, TTL и очистка", "admin", t_sqlite_cache)
    run_check("миграции: вверх с нуля == schema.sql, откат и повторный подъём", "admin", t_migrations_roundtrip)

    failed = [r for r in RESULTS if not r["ok"]]
    payload = {"lang": args.lang, "round": args.round,
               "env": {k: os.environ.get(k, "") for k in ("LP_ISOLATION_LEVEL", "LP_LOG_LEVEL", "LP_DB_NAME")},
               "total": len(RESULTS), "failed": len(failed), "results": RESULTS}
    Path(args.out).write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"checks={len(RESULTS)} failed={len(failed)} lang={args.lang}")
    for r in failed:
        print("FAIL", r["role"], "|", r["check"], "|", r["detail"][:400].replace("\n", " "))
    return 0


if __name__ == "__main__":
    sys.exit(main())
