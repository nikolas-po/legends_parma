-- Откат миграции 2026_12_10__tour_status_triggers.sql.
-- Возвращает состояние до миграции: триггеров статусов туров нет.
-- Выполняется командой: python database/migrate.py rollback (только для последней применённой миграции).

DROP TRIGGER IF EXISTS trg_tour_initial_status;
DROP TRIGGER IF EXISTS trg_tour_status_transition;
