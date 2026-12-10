import unittest
from datetime import date

import services
from services import ROLE_USER, Session


class BusinessValidationTests(unittest.TestCase):
    def test_remembered_regular_user_gets_automatic_session(self):
        challenge = services.LoginChallenge(
            Session(5, "tourist", "Турист", ROLE_USER),
            True,
        )
        with (
            unittest.mock.patch.object(
                services, "remembered_credentials", return_value=("tourist", "Secret123")
            ),
            unittest.mock.patch.object(services, "authenticate", return_value=challenge),
            unittest.mock.patch.object(services.AuditRepo, "log") as audit,
        ):
            session = services.remembered_user_login()

        self.assertIs(session, services.get_session())
        self.assertTrue(session.role == ROLE_USER)
        audit.assert_called_once_with(
            "Вход", "Успех", 5, "tourist", "Автоматический вход"
        )
        services.set_session(None)

    def test_remembered_admin_does_not_get_automatic_session(self):
        challenge = services.LoginChallenge(
            Session(1, "admin", "Администратор", services.ROLE_ADMIN),
            True,
        )
        with (
            unittest.mock.patch.object(
                services, "remembered_credentials", return_value=("admin", "Secret123")
            ),
            unittest.mock.patch.object(services, "authenticate", return_value=challenge),
            unittest.mock.patch.object(services, "remember_credentials") as remember,
        ):
            session = services.remembered_user_login()

        self.assertIsNone(session)
        self.assertIsNone(services.get_session())
        remember.assert_called_once_with(None, None)

    def test_remember_credentials_stores_password_with_protection(self):
        with (
            unittest.mock.patch.object(services, "set_setting") as set_setting,
            unittest.mock.patch.object(services, "protect_secret", return_value="dpapi:v1:protected") as protect,
        ):
            services.remember_credentials("tourist", "Secret123")

        protect.assert_called_once_with("Secret123")
        self.assertEqual(
            set_setting.call_args_list,
            [
                unittest.mock.call("remember_login", "tourist"),
                unittest.mock.call("remember_password", "dpapi:v1:protected"),
            ],
        )

    def test_remember_credentials_can_be_cleared(self):
        with unittest.mock.patch.object(services, "delete_setting") as delete_setting:
            services.remember_credentials(None, None)

        self.assertEqual(
            delete_setting.call_args_list,
            [
                unittest.mock.call("remember_login"),
                unittest.mock.call("remember_password"),
            ],
        )

    def test_admin_can_delete_tour_and_audit_it(self):
        admin = Session(1, "admin", "Администратор", "Администратор")
        tour = {
            "id": 12,
            "name": "Поход",
            "user_account_id": 1,
            "status": "Запланирован",
        }
        with (
            unittest.mock.patch.object(services.TourRepo, "delete") as delete_tour,
            unittest.mock.patch.object(services.AuditRepo, "log") as audit,
        ):
            services.delete_tour(admin, tour)

        delete_tour.assert_called_once_with(12)
        audit.assert_called_once_with(
            "Удаление тура", "Успех", 1, "Поход", "id=12"
        )

    def test_regular_user_cannot_delete_another_users_tour(self):
        user = Session(3, "user", "Пользователь", ROLE_USER)
        tour = {
            "id": 12,
            "name": "Поход",
            "user_account_id": 7,
            "status": "Запланирован",
        }
        with unittest.mock.patch.object(services.TourRepo, "delete") as delete_tour:
            with self.assertRaises(services.PermissionDenied):
                services.delete_tour(user, tour)
        delete_tour.assert_not_called()

    def test_route_requires_name_and_positive_distance_and_duration(self):
        errors = services.validate_route({
            "name": " ",
            "route_type": "Горный",
            "region": "Республика Коми",
            "distance_km": 0,
            "duration_h": -1,
        })

        self.assertIn("name", errors)
        self.assertIn("distance_km", errors)
        self.assertIn("duration_h", errors)

    def test_point_rejects_out_of_range_latitude_and_missing_reserve(self):
        errors = services.validate_point({
            "name": "Вершина",
            "latitude": 95,
            "longitude": 60,
            "altitude_m": 100,
            "reserve_id": None,
        })

        self.assertIn("point_lat", errors)
        self.assertIn("point_reserve", errors)

    def test_tour_rejects_end_date_before_start(self):
        errors = services.validate_tour(
            "Поход",
            date(2026, 7, 10),
            date(2026, 7, 9),
            status_id=1,
            route_ids=[1],
        )

        self.assertIn("end", errors)

    def test_tour_requires_at_least_one_route(self):
        errors = services.validate_tour(
            "Поход",
            date(2026, 7, 9),
            date(2026, 7, 10),
            status_id=1,
            route_ids=[],
        )

        self.assertIn("routes", errors)

    def test_tour_status_machine_allows_forward_progress_and_cancellation(self):
        services.validate_tour_status_transition("Запланирован", "В процессе")
        services.validate_tour_status_transition("В процессе", "Завершён")
        services.validate_tour_status_transition("Запланирован", "Отменён")
        self.assertEqual(
            services.available_tour_statuses("Запланирован"),
            frozenset(("Запланирован", "В процессе", "Отменён")),
        )

    def test_tour_status_machine_rejects_skipped_and_terminal_transitions(self):
        for current, target in (
            ("Запланирован", "Завершён"),
            ("Завершён", "В процессе"),
            ("Отменён", "Запланирован"),
        ):
            with self.subTest(current=current, target=target):
                with self.assertRaises(services.ServiceError):
                    services.validate_tour_status_transition(current, target)

    def test_new_tour_must_start_as_planned(self):
        with self.assertRaises(services.ServiceError):
            services.validate_tour_status_transition(None, "В процессе")

    def test_registration_rejects_invalid_login_and_weak_password(self):
        errors = services.validate_registration("a!", "Имя", "weak", "different")

        self.assertIn("login", errors)
        self.assertIn("password", errors)
        self.assertIn("password2", errors)

    def test_admin_can_reset_password_and_new_hash_is_usable(self):
        admin = Session(1, "admin", "Администратор", "Администратор")
        user = {"id": 2, "login": "tourist"}
        with (
            unittest.mock.patch.object(services.UserRepo, "set_password_hash") as save_hash,
            unittest.mock.patch.object(services.AuditRepo, "log") as audit,
        ):
            services.reset_user_password(admin, user, "NewPass123")

        saved = save_hash.call_args.args[1]
        self.assertTrue(services.check_password("NewPass123", saved))
        audit.assert_called_once_with("Сброс пароля", "Успех", 1, "tourist")

    def test_non_admin_cannot_reset_password(self):
        user = {"id": 2, "login": "tourist"}
        with unittest.mock.patch.object(services.UserRepo, "set_password_hash") as save_hash:
            with self.assertRaises(services.PermissionDenied):
                services.reset_user_password(
                    Session(3, "user", "Пользователь", ROLE_USER), user, "NewPass123"
                )
        save_hash.assert_not_called()

    def test_admin_password_reset_rejects_weak_password(self):
        with unittest.mock.patch.object(services.UserRepo, "set_password_hash") as save_hash:
            with self.assertRaises(services.ValidationError):
                services.reset_user_password(
                    Session(1, "admin", "Администратор", "Администратор"),
                    {"id": 2, "login": "tourist"},
                    "weak",
                )
        save_hash.assert_not_called()

    def test_admin_can_change_user_name_and_audit_it(self):
        admin = Session(1, "admin", "Администратор", "Администратор")
        user = {"id": 2, "login": "tourist"}
        with (
            unittest.mock.patch.object(services.UserRepo, "set_name") as save_name,
            unittest.mock.patch.object(services.AuditRepo, "log") as audit,
        ):
            services.change_user_name(admin, user, "  Новый пользователь  ")

        save_name.assert_called_once_with(2, "Новый пользователь")
        audit.assert_called_once_with("Изменение имени", "Успех", 1, "tourist")

    def test_user_name_change_rejects_empty_or_long_name(self):
        admin = Session(1, "admin", "Администратор", "Администратор")
        user = {"id": 2, "login": "tourist"}
        with unittest.mock.patch.object(services.UserRepo, "set_name") as save_name:
            for name in ("  ", "x" * 101):
                with self.subTest(name_length=len(name)):
                    with self.assertRaises(services.ValidationError):
                        services.change_user_name(admin, user, name)
        save_name.assert_not_called()

    def test_non_admin_cannot_change_user_name(self):
        user = {"id": 2, "login": "tourist"}
        with unittest.mock.patch.object(services.UserRepo, "set_name") as save_name:
            with self.assertRaises(services.PermissionDenied):
                services.change_user_name(
                    Session(3, "user", "Пользователь", ROLE_USER), user, "Новое имя"
                )
        save_name.assert_not_called()

    def test_pagination_clamps_pages_and_returns_expected_slice(self):
        records = [{"id": number} for number in range(7)]

        page, count = services.paginate_records(records, 1, 3)
        last_page, _ = services.paginate_records(records, 99, 3)

        self.assertEqual([row["id"] for row in page], [3, 4, 5])
        self.assertEqual([row["id"] for row in last_page], [6])
        self.assertEqual(count, 3)

    def test_pagination_rejects_invalid_page_size(self):
        with self.assertRaises(ValueError):
            services.paginate_records([], 0, 0)

    def test_registration_race_reports_occupied_login(self):
        with (
            unittest.mock.patch.object(
                services.UserRepo, "login_exists", side_effect=[False, True]
            ),
            unittest.mock.patch.object(
                services.UserRepo, "create",
                side_effect=services.IntegrityViolation("duplicate"),
            ),
        ):
            with self.assertRaises(services.ValidationError) as raised:
                services.register_user("user_1", "Имя", "StrongPass1", "StrongPass1")

        self.assertEqual(raised.exception.errors, {"login": "Логин уже занят"})

    def test_long_password_can_be_hashed_and_verified(self):
        password = "я" * 36 + "1a"

        password_hash = services.hash_password(password)

        self.assertTrue(services.check_password(password, password_hash))
        self.assertFalse(services.check_password(password + "x", password_hash))

    def test_long_password_legacy_bcrypt_hash_remains_usable(self):
        password = "a" * 71 + "1bc"
        legacy_hash = services.bcrypt.hashpw(
            password.encode("utf-8")[:72], services.bcrypt.gensalt()
        ).decode("utf-8")

        self.assertTrue(services.check_password(password, legacy_hash))

    def test_repeated_review_updates_existing_review(self):
        session = Session(5, "user", "Пользователь", ROLE_USER)
        existing = {"id": 12}
        with (
            unittest.mock.patch.object(services.RouteRepo, "get", return_value={"id": 7, "is_deleted": False}),
            unittest.mock.patch.object(services.ReviewRepo, "get_user_review", return_value=existing),
            unittest.mock.patch.object(services.ReviewRepo, "update") as update_review,
            unittest.mock.patch.object(services.AuditRepo, "log"),
        ):
            changed = services.save_review(session, 7, 5, "Отличный маршрут")

        self.assertTrue(changed)
        update_review.assert_called_once_with(12, 5, "Отличный маршрут")


if __name__ == "__main__":
    unittest.main()
