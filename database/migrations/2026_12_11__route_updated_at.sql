-- Время последнего изменения маршрута: нужно для разрешения конфликтов офлайн-очереди
-- (правило «последняя запись побеждает»). Значение обновляется автоматически при каждом изменении строки.
-- Миграция идемпотентна: колонка добавляется, только если её ещё нет.

USE legends_parma;

SET @has_updated_at = (
    SELECT COUNT(*) FROM information_schema.COLUMNS
    WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'route' AND COLUMN_NAME = 'updated_at'
);
SET @ddl = IF(@has_updated_at = 0,
    'ALTER TABLE route ADD COLUMN updated_at DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3)',
    'SELECT 1');
PREPARE stmt FROM @ddl;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;
