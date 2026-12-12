-- Сводка отзывов для каталога маршрутов.
-- route.rating_avg и route.rating_count хранят среднюю оценку и число отзывов. Их поддерживают триггеры
-- на review, поэтому список маршрутов не считает AVG по отзывам для каждой строки (коррелированный подзапрос).
-- Колонка updated_at маршрута не меняется: по ней работает разрешение конфликтов очереди изменений (1.9),
-- и пересчёт рейтинга не должен выглядеть как правка маршрута. Поэтому во всех UPDATE задано updated_at = updated_at.
-- Миграция идемпотентна: колонки добавляются, только если их нет; триггеры пересоздаются.
-- Покрывающий индекс idx_route_list_cov (is_deleted, name, id, поля списка, сводка) заменяет idx_route_deleted_name:
--   его префикс полностью входит в новый индекс. Список маршрутов читается из индекса без обращения к строкам таблицы.
-- Представление v_route_catalog — маршруты со сводкой (без соединений).

USE legends_parma;

SET @has_col = (
    SELECT COUNT(*) FROM information_schema.COLUMNS
    WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'route' AND COLUMN_NAME = 'rating_avg'
);
SET @ddl = IF(@has_col = 0,
    'ALTER TABLE route ADD COLUMN rating_avg DECIMAL(5, 4) NULL, ADD COLUMN rating_count INT UNSIGNED NOT NULL DEFAULT 0',
    'SELECT 1');
PREPARE stmt FROM @ddl;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;

UPDATE route r
LEFT JOIN (
    SELECT route_id, AVG(rating) AS avg_rating, COUNT(*) AS cnt
    FROM review GROUP BY route_id
) s ON s.route_id = r.id
SET r.rating_avg = s.avg_rating,
    r.rating_count = COALESCE(s.cnt, 0),
    r.updated_at = r.updated_at;

SET @has_index = (
    SELECT COUNT(DISTINCT INDEX_NAME) FROM information_schema.STATISTICS
    WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'route' AND INDEX_NAME = 'idx_route_list_cov'
);
SET @ddl = IF(@has_index = 0,
    'ALTER TABLE route ADD INDEX idx_route_list_cov (is_deleted, name, id, route_type, region, distance_km, duration_h, user_account_id, deleted_at, rating_avg, rating_count)',
    'SELECT 1');
PREPARE stmt FROM @ddl;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;

SET @has_index = (
    SELECT COUNT(DISTINCT INDEX_NAME) FROM information_schema.STATISTICS
    WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'route' AND INDEX_NAME = 'idx_route_deleted_name'
);
SET @ddl = IF(@has_index = 1,
    'ALTER TABLE route DROP INDEX idx_route_deleted_name',
    'SELECT 1');
PREPARE stmt FROM @ddl;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;

DROP TRIGGER IF EXISTS trg_review_rating_ai;
DROP TRIGGER IF EXISTS trg_review_rating_au;
DROP TRIGGER IF EXISTS trg_review_rating_ad;

DELIMITER //
CREATE TRIGGER trg_review_rating_ai
AFTER INSERT ON review
FOR EACH ROW
BEGIN
    UPDATE route r
    SET r.rating_avg = (SELECT AVG(rv.rating) FROM review rv WHERE rv.route_id = NEW.route_id),
        r.rating_count = (SELECT COUNT(*) FROM review rv WHERE rv.route_id = NEW.route_id),
        r.updated_at = r.updated_at
    WHERE r.id = NEW.route_id;
END//

CREATE TRIGGER trg_review_rating_au
AFTER UPDATE ON review
FOR EACH ROW
BEGIN
    UPDATE route r
    SET r.rating_avg = (SELECT AVG(rv.rating) FROM review rv WHERE rv.route_id = OLD.route_id),
        r.rating_count = (SELECT COUNT(*) FROM review rv WHERE rv.route_id = OLD.route_id),
        r.updated_at = r.updated_at
    WHERE r.id = OLD.route_id;
    IF NEW.route_id <> OLD.route_id THEN
        UPDATE route r
        SET r.rating_avg = (SELECT AVG(rv.rating) FROM review rv WHERE rv.route_id = NEW.route_id),
            r.rating_count = (SELECT COUNT(*) FROM review rv WHERE rv.route_id = NEW.route_id),
            r.updated_at = r.updated_at
        WHERE r.id = NEW.route_id;
    END IF;
END//

CREATE TRIGGER trg_review_rating_ad
AFTER DELETE ON review
FOR EACH ROW
BEGIN
    UPDATE route r
    SET r.rating_avg = (SELECT AVG(rv.rating) FROM review rv WHERE rv.route_id = OLD.route_id),
        r.rating_count = (SELECT COUNT(*) FROM review rv WHERE rv.route_id = OLD.route_id),
        r.updated_at = r.updated_at
    WHERE r.id = OLD.route_id;
END//
DELIMITER ;

CREATE OR REPLACE VIEW v_route_catalog AS
SELECT r.id, r.name, r.description, r.route_type, r.distance_km, r.duration_h, r.region,
       r.is_deleted, r.deleted_at, r.user_account_id, r.updated_at,
       COALESCE(r.rating_avg, 0) AS avg_rating, r.rating_count
FROM route r;
