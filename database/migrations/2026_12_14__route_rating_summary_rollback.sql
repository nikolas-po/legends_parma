-- Откат миграции 2026_12_14__route_rating_summary: удаляет представление v_route_catalog,
-- триггеры пересчёта рейтинга, покрывающий индекс idx_route_list_cov и колонки rating_avg, rating_count;
-- восстанавливает индекс idx_route_deleted_name (состояние после 2026_12_13). Идемпотентен.

USE legends_parma;

DROP VIEW IF EXISTS v_route_catalog;

SET @has_index = (
    SELECT COUNT(DISTINCT INDEX_NAME) FROM information_schema.STATISTICS
    WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'route' AND INDEX_NAME = 'idx_route_deleted_name'
);
SET @ddl = IF(@has_index = 0,
    'ALTER TABLE route ADD INDEX idx_route_deleted_name (is_deleted, name)',
    'SELECT 1');
PREPARE stmt FROM @ddl;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;

SET @has_index = (
    SELECT COUNT(DISTINCT INDEX_NAME) FROM information_schema.STATISTICS
    WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'route' AND INDEX_NAME = 'idx_route_list_cov'
);
SET @ddl = IF(@has_index = 1,
    'ALTER TABLE route DROP INDEX idx_route_list_cov',
    'SELECT 1');
PREPARE stmt FROM @ddl;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;
DROP TRIGGER IF EXISTS trg_review_rating_ai;
DROP TRIGGER IF EXISTS trg_review_rating_au;
DROP TRIGGER IF EXISTS trg_review_rating_ad;

SET @has_col = (
    SELECT COUNT(*) FROM information_schema.COLUMNS
    WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'route' AND COLUMN_NAME = 'rating_avg'
);
SET @ddl = IF(@has_col = 1,
    'ALTER TABLE route DROP COLUMN rating_avg, DROP COLUMN rating_count',
    'SELECT 1');
PREPARE stmt FROM @ddl;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;
