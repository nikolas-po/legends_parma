-- Откат миграции 2026_12_11__route_updated_at: удаляет колонку updated_at из таблицы route.
-- Идемпотентен: если колонки нет, ничего не делает.

USE legends_parma;

SET @has_updated_at = (
    SELECT COUNT(*) FROM information_schema.COLUMNS
    WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'route' AND COLUMN_NAME = 'updated_at'
);
SET @ddl = IF(@has_updated_at = 1,
    'ALTER TABLE route DROP COLUMN updated_at',
    'SELECT 1');
PREPARE stmt FROM @ddl;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;
