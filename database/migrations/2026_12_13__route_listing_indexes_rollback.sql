-- Откат миграции 2026_12_13__route_listing_indexes: удаляет индексы idx_route_deleted_name
-- и idx_route_deleted_region. Идемпотентен: если индекса нет, ничего не делает.

USE legends_parma;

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

SET @has_index = (
    SELECT COUNT(DISTINCT INDEX_NAME) FROM information_schema.STATISTICS
    WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'route' AND INDEX_NAME = 'idx_route_deleted_region'
);
SET @ddl = IF(@has_index = 1,
    'ALTER TABLE route DROP INDEX idx_route_deleted_region',
    'SELECT 1');
PREPARE stmt FROM @ddl;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;
