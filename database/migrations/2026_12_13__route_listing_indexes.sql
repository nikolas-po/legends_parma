-- Индексы для каталога маршрутов.
-- idx_route_deleted_name: страница «WHERE is_deleted = 0 ORDER BY name, id LIMIT ...» читает строки
--   в порядке индекса и останавливается после страницы, без сортировки всей таблицы.
-- idx_route_deleted_region: список регионов «SELECT DISTINCT region ... WHERE is_deleted = 0» берётся
--   из индекса без временной таблицы.
-- Миграция идемпотентна: индекс создаётся, только если его ещё нет.

USE legends_parma;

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
    WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'route' AND INDEX_NAME = 'idx_route_deleted_region'
);
SET @ddl = IF(@has_index = 0,
    'ALTER TABLE route ADD INDEX idx_route_deleted_region (is_deleted, region)',
    'SELECT 1');
PREPARE stmt FROM @ddl;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;
