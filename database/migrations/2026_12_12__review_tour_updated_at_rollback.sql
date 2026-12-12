-- Откат миграции 2026_12_12__review_tour_updated_at: удаляет updated_at из таблиц review и tour.
-- Идемпотентен: если колонки нет, ничего не делает.

USE legends_parma;

SET @has_updated_at = (
    SELECT COUNT(*) FROM information_schema.COLUMNS
    WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'review' AND COLUMN_NAME = 'updated_at'
);
SET @ddl = IF(@has_updated_at = 1,
    'ALTER TABLE review DROP COLUMN updated_at',
    'SELECT 1');
PREPARE stmt FROM @ddl;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;

SET @has_updated_at = (
    SELECT COUNT(*) FROM information_schema.COLUMNS
    WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'tour' AND COLUMN_NAME = 'updated_at'
);
SET @ddl = IF(@has_updated_at = 1,
    'ALTER TABLE tour DROP COLUMN updated_at',
    'SELECT 1');
PREPARE stmt FROM @ddl;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;
