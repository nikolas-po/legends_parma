import contextlib
import json
import tempfile
import time
import unittest
from datetime import date
from pathlib import Path
from unittest.mock import patch

import connection
import services
from connection import ChangeQueueRepo, ConnectionUnavailable

ROUTE_DATA = {
    "name": "Тестовый маршрут",
    "route_type": "Пеший",
    "region": "Республика Коми",
    "distance_km": 5,
    "duration_h": 2,
    "description": "Описание",
}


class ChangeQueueTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.mkdtemp()
        self.addCleanup(lambda: __import__("shutil").rmtree(tmp, ignore_errors=True))
        path_patch = patch.object(connection, "SQLITE_PATH", Path(tmp) / "queue.db")
        path_patch.start()
        self.addCleanup(path_patch.stop)
        connection.init_sqlite()

        self.user = services.Session(user_id=7, login="u", name="U", role=services.ROLE_USER)
        self.admin = services.Session(user_id=1, login="a", name="A", role=services.ROLE_ADMIN)

        for attr in ("save", "get", "soft_delete", "version"):
            p = patch.object(services.RouteRepo, attr)
            setattr(self, attr, p.start())
            self.addCleanup(p.stop)
        audit = patch.object(services.AuditRepo, "log")
        audit.start()
        self.addCleanup(audit.stop)
        tx = patch.object(services, "mysql_transaction", lambda: contextlib.nullcontext())
        tx.start()
        self.addCleanup(tx.stop)

    def _statuses(self):
        return [row["status"] for row in ChangeQueueRepo.recent()]

    # --- постановка в очередь ---

    def test_offline_create_is_queued_and_returns_none(self):
        self.save.side_effect = ConnectionUnavailable("нет связи")
        result = services.save_route(self.user, None, dict(ROUTE_DATA), [])
        self.assertIsNone(result)
        self.assertEqual(ChangeQueueRepo.pending_count(), 1)
        payload = json.loads(ChangeQueueRepo.recent()[0]["payload"])
        self.assertEqual(payload["data"]["name"], "Тестовый маршрут")
        self.assertEqual(payload["user_id"], 7)

    # --- отправка и правило «последняя запись побеждает» ---

    def test_update_is_rejected_when_server_version_is_newer(self):
        queued_at = time.time()
        ChangeQueueRepo.add(services.CHANGE_ROUTE_SAVE, {
            "route_id": 3, "data": dict(ROUTE_DATA), "points": [], "removed_point_ids": [],
            "user_id": 7, "role": services.ROLE_USER,
        }, queued_at)
        self.version.return_value = {"is_deleted": False, "version": queued_at + 60}
        self.get.return_value = {"id": 3, "is_deleted": 0, "user_account_id": 7}
        counts = services.flush_change_queue()
        self.assertEqual(counts["conflicts"], 1)
        self.save.assert_not_called()
        self.assertEqual(self._statuses(), [connection.CHANGE_CONFLICT])

    def test_delete_conflicts_when_server_version_is_newer(self):
        queued_at = time.time()
        ChangeQueueRepo.add(services.CHANGE_ROUTE_DELETE, {
            "route_id": 3, "name": "Маршрут", "author_id": 7, "user_id": 7, "role": services.ROLE_USER,
        }, queued_at)
        self.version.return_value = {"is_deleted": False, "version": queued_at + 5}
        self.assertEqual(services.flush_change_queue()["conflicts"], 1)
        self.soft_delete.assert_not_called()

    def test_queued_change_without_rights_is_marked_failed(self):
        ChangeQueueRepo.add(services.CHANGE_ROUTE_DELETE, {
            "route_id": 3, "name": "Маршрут", "author_id": 5, "user_id": 7, "role": services.ROLE_USER,
        }, time.time())
        self.version.return_value = {"is_deleted": False, "version": 0.0}
        self.assertEqual(services.flush_change_queue()["failed"], 1)
        self.soft_delete.assert_not_called()
        self.assertEqual(self._statuses(), [connection.CHANGE_FAILED])

    def test_flush_stops_while_mysql_is_unavailable(self):
        now = time.time()
        for offset in (2, 1):
            ChangeQueueRepo.add(services.CHANGE_ROUTE_DELETE, {
                "route_id": 3, "name": "Маршрут", "author_id": 7, "user_id": 7,
                "role": services.ROLE_USER,
            }, now - offset)
        self.version.side_effect = ConnectionUnavailable("нет связи")
        counts = services.flush_change_queue()
        self.assertEqual(counts["pending"], 2)
        self.assertEqual(ChangeQueueRepo.pending_count(), 2)


class ReviewTourQueueTests(unittest.TestCase):
    """Офлайн-очередь для отзывов и туров: постановка, правило «последняя запись побеждает», права и статусы."""

    def setUp(self):
        tmp = tempfile.mkdtemp()
        self.addCleanup(lambda: __import__("shutil").rmtree(tmp, ignore_errors=True))
        path_patch = patch.object(connection, "SQLITE_PATH", Path(tmp) / "queue.db")
        path_patch.start()
        self.addCleanup(path_patch.stop)
        connection.init_sqlite()

        self.user = services.Session(user_id=7, login="u", name="U", role=services.ROLE_USER)
        self.admin = services.Session(user_id=1, login="a", name="A", role=services.ROLE_ADMIN)
        self.other_user = services.Session(user_id=9, login="o", name="O", role=services.ROLE_USER)

        self.route_version = self._patch(services.RouteRepo, "version")
        self.route_get = self._patch(services.RouteRepo, "get")
        self.review_get_user = self._patch(services.ReviewRepo, "get_user_review")
        self.review_version = self._patch(services.ReviewRepo, "version_for_user")
        self.review_create = self._patch(services.ReviewRepo, "create")
        self.review_update = self._patch(services.ReviewRepo, "update")
        self.tour_get = self._patch(services.TourRepo, "get")
        self.tour_statuses = self._patch(services.TourRepo, "statuses")
        self.tour_version = self._patch(services.TourRepo, "version")
        self.tour_save = self._patch(services.TourRepo, "save")
        self._patch(services.AuditRepo, "log")
        tx = patch.object(services, "mysql_transaction", lambda: contextlib.nullcontext())
        tx.start()
        self.addCleanup(tx.stop)

        self.route_get.return_value = {"id": 3, "is_deleted": 0, "user_account_id": 7}
        self.route_version.return_value = {"is_deleted": 0, "version": 0.0}
        self.review_get_user.return_value = None
        self.review_version.return_value = None
        self.tour_version.return_value = None
        self.tour_statuses.return_value = [
            {"id": 1, "name": "Запланирован"}, {"id": 2, "name": "В процессе"},
            {"id": 3, "name": "Завершён"}, {"id": 4, "name": "Отменён"},
        ]
        self.tour_save.return_value = 55

    def _patch(self, owner, attr):
        p = patch.object(owner, attr)
        mock = p.start()
        self.addCleanup(p.stop)
        return mock

    def _queue_only(self, op):
        return [json.loads(row["payload"]) for row in ChangeQueueRepo.pending()
                if row["op"] == op]

    def _statuses(self):
        return [row["status"] for row in ChangeQueueRepo.recent()]

    def _tour_payload(self, **overrides):
        data = dict(tour_id=None, name="Тур", start=date(2027, 5, 1), end=date(2027, 5, 3),
                    status_id=1, route_ids=[3])
        data.update(overrides)
        return data

    # --- отзывы ---

    def test_queued_review_update_conflicts_with_newer_server_review(self):
        queued_at = time.time()
        ChangeQueueRepo.add(services.CHANGE_REVIEW_SAVE, {
            "route_id": 3, "user_id": 7, "role": services.ROLE_USER, "rating": 2, "text": "Старый",
        }, queued_at)
        self.review_version.return_value = {"id": 11, "version": queued_at + 60}
        counts = services.flush_change_queue()
        self.assertEqual(counts["conflicts"], 1)
        self.review_update.assert_not_called()
        self.assertEqual(self._statuses(), [connection.CHANGE_CONFLICT])

    # --- туры ---

    def test_queued_tour_with_forbidden_status_jump_fails(self):
        queued_at = time.time()
        # на сервере тур «Завершён», в очереди — переход в «В процессе»: недопустимо
        ChangeQueueRepo.add(services.CHANGE_TOUR_SAVE, self._tour_payload(tour_id=55, status_id=2) | {
            "start": "2027-05-01", "end": "2027-05-03", "user_id": 7, "role": services.ROLE_USER,
        }, queued_at)
        self.tour_version.return_value = {"user_account_id": 7, "tour_status_id": 3,
                                          "version": queued_at - 60}
        counts = services.flush_change_queue()
        self.assertEqual(counts["failed"], 1)
        self.tour_save.assert_not_called()
        self.assertEqual(self._statuses(), [connection.CHANGE_FAILED])


if __name__ == "__main__":
    unittest.main()
