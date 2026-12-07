import unittest
from datetime import date

import services
from services import ROLE_USER, Session


class BusinessValidationTests(unittest.TestCase):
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

    def test_registration_rejects_invalid_login_and_weak_password(self):
        errors = services.validate_registration("a!", "Имя", "weak", "different")

        self.assertIn("login", errors)
        self.assertIn("password", errors)
        self.assertIn("password2", errors)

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
            unittest.mock.patch.object(services.ReviewRepo, "get_user_review", return_value=existing),
            unittest.mock.patch.object(services.ReviewRepo, "update") as update_review,
            unittest.mock.patch.object(services.AuditRepo, "log"),
        ):
            changed = services.save_review(session, 7, 5, "Отличный маршрут")

        self.assertTrue(changed)
        update_review.assert_called_once_with(12, 5, "Отличный маршрут")


if __name__ == "__main__":
    unittest.main()
