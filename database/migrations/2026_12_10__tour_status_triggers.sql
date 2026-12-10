-- Триггеры статусов туров.
-- Миграция идемпотентна: старые триггеры удаляются и создаются заново.
-- Нужна потому, что начальная миграция 2026_01_01 их не содержит, а schema.sql — содержит.

USE legends_parma;

DROP TRIGGER IF EXISTS trg_tour_initial_status;
DROP TRIGGER IF EXISTS trg_tour_status_transition;

DELIMITER //
CREATE TRIGGER trg_tour_initial_status
BEFORE INSERT ON tour
FOR EACH ROW
BEGIN
    DECLARE new_status VARCHAR(30);
    SELECT name INTO new_status
    FROM tour_status
    WHERE id = NEW.tour_status_id;
    IF new_status <> 'Запланирован' THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'A new tour must have the planned status';
    END IF;
END//

CREATE TRIGGER trg_tour_status_transition
BEFORE UPDATE ON tour
FOR EACH ROW
BEGIN
    DECLARE old_status VARCHAR(30);
    DECLARE new_status VARCHAR(30);
    SELECT name INTO old_status
    FROM tour_status
    WHERE id = OLD.tour_status_id;
    SELECT name INTO new_status
    FROM tour_status
    WHERE id = NEW.tour_status_id;
    IF new_status <> old_status
       AND NOT (
           (old_status = 'Запланирован'
                AND new_status IN ('В процессе', 'Отменён'))
           OR (old_status = 'В процессе'
                AND new_status IN ('Завершён', 'Отменён'))
       ) THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'Invalid tour status transition';
    END IF;
END//
DELIMITER ;
