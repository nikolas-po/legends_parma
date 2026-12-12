SET NAMES utf8mb4;

CREATE DATABASE IF NOT EXISTS legends_parma
    CHARACTER SET utf8mb4
    COLLATE utf8mb4_0900_ai_ci;
USE legends_parma;

CREATE TABLE IF NOT EXISTS user_account (
    id BIGINT NOT NULL AUTO_INCREMENT,
    login VARCHAR(50) NOT NULL,
    name VARCHAR(100) NOT NULL,
    password_hash VARCHAR(255) NOT NULL,
    role VARCHAR(20) NOT NULL DEFAULT 'Пользователь',
    is_blocked BOOLEAN NOT NULL DEFAULT FALSE,
    totp_secret VARCHAR(1024) NULL,
    totp_enabled BOOLEAN NOT NULL DEFAULT FALSE,
    totp_last_step BIGINT NULL,
    PRIMARY KEY (id),
    UNIQUE KEY uq_user_account_login (login),
    CONSTRAINT chk_user_account_role
        CHECK (role IN ('Пользователь', 'Администратор'))
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS reserve (
    id BIGINT NOT NULL AUTO_INCREMENT,
    name VARCHAR(150) NOT NULL,
    description MEDIUMTEXT NOT NULL,
    region VARCHAR(100) NOT NULL,
    PRIMARY KEY (id),
    KEY idx_reserve_region (region)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS route (
    id BIGINT NOT NULL AUTO_INCREMENT,
    name VARCHAR(150) NOT NULL,
    description MEDIUMTEXT NOT NULL,
    route_type VARCHAR(50) NOT NULL,
    distance_km DECIMAL(8, 2) NOT NULL,
    duration_h DECIMAL(6, 2) NOT NULL,
    region VARCHAR(100) NOT NULL,
    is_deleted BOOLEAN NOT NULL DEFAULT FALSE,
    deleted_at DATETIME NULL,
    updated_at DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3),
    user_account_id BIGINT NOT NULL,
    rating_avg DECIMAL(5, 4) NULL,
    rating_count INT UNSIGNED NOT NULL DEFAULT 0,
    PRIMARY KEY (id),
    KEY idx_route_name (name),
    KEY idx_route_deleted (is_deleted),
    KEY idx_route_filters (is_deleted, route_type, region, name),
    KEY idx_route_deleted_region (is_deleted, region),
    KEY idx_route_list_cov (is_deleted, name, id, route_type, region, distance_km, duration_h, user_account_id, deleted_at, rating_avg, rating_count),
    KEY idx_route_author (user_account_id),
    CONSTRAINT chk_route_type CHECK (route_type IN ('Пеший', 'Водный', 'Горный')),
    CONSTRAINT chk_route_distance CHECK (distance_km > 0),
    CONSTRAINT chk_route_duration CHECK (duration_h > 0),
    CONSTRAINT chk_route_deleted_at
        CHECK ((is_deleted = FALSE AND deleted_at IS NULL)
            OR (is_deleted = TRUE AND deleted_at IS NOT NULL)),
    CONSTRAINT fk_route_author FOREIGN KEY (user_account_id)
        REFERENCES user_account (id) ON DELETE RESTRICT
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS point (
    id BIGINT NOT NULL AUTO_INCREMENT,
    name VARCHAR(150) NOT NULL,
    description MEDIUMTEXT NOT NULL,
    latitude DECIMAL(9, 6) NOT NULL,
    longitude DECIMAL(9, 6) NOT NULL,
    altitude_m DECIMAL(8, 2) NOT NULL DEFAULT 0,
    reserve_id BIGINT NOT NULL,
    PRIMARY KEY (id),
    KEY idx_point_reserve (reserve_id),
    CONSTRAINT chk_point_latitude CHECK (latitude BETWEEN -90 AND 90),
    CONSTRAINT chk_point_longitude CHECK (longitude BETWEEN -180 AND 180),
    CONSTRAINT chk_point_altitude CHECK (altitude_m >= 0),
    CONSTRAINT fk_point_reserve FOREIGN KEY (reserve_id)
        REFERENCES reserve (id) ON DELETE RESTRICT
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS point_route (
    route_id BIGINT NOT NULL,
    point_id BIGINT NOT NULL,
    PRIMARY KEY (route_id, point_id),
    KEY idx_point_route_point (point_id),
    CONSTRAINT fk_point_route_route FOREIGN KEY (route_id)
        REFERENCES route (id) ON DELETE CASCADE,
    CONSTRAINT fk_point_route_point FOREIGN KEY (point_id)
        REFERENCES point (id) ON DELETE CASCADE
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS tour_status (
    id BIGINT NOT NULL AUTO_INCREMENT,
    name VARCHAR(30) NOT NULL,
    PRIMARY KEY (id),
    UNIQUE KEY uq_tour_status_name (name)
) ENGINE=InnoDB;

INSERT IGNORE INTO tour_status (id, name) VALUES
    (1, 'Запланирован'),
    (2, 'В процессе'),
    (3, 'Завершён'),
    (4, 'Отменён');

CREATE TABLE IF NOT EXISTS tour (
    id BIGINT NOT NULL AUTO_INCREMENT,
    name VARCHAR(150) NOT NULL,
    start_date DATE NOT NULL,
    end_date DATE NOT NULL,
    tour_status_id BIGINT NOT NULL,
    user_account_id BIGINT NOT NULL,
    updated_at DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3),
    PRIMARY KEY (id),
    KEY idx_tour_start_date (start_date),
    KEY idx_tour_status (tour_status_id),
    KEY idx_tour_organizer (user_account_id),
    CONSTRAINT chk_tour_dates CHECK (end_date >= start_date),
    CONSTRAINT fk_tour_status FOREIGN KEY (tour_status_id)
        REFERENCES tour_status (id) ON DELETE RESTRICT,
    CONSTRAINT fk_tour_organizer FOREIGN KEY (user_account_id)
        REFERENCES user_account (id) ON DELETE RESTRICT
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS route_tour (
    route_id BIGINT NOT NULL,
    tour_id BIGINT NOT NULL,
    PRIMARY KEY (route_id, tour_id),
    KEY idx_route_tour_tour (tour_id),
    CONSTRAINT fk_route_tour_route FOREIGN KEY (route_id)
        REFERENCES route (id) ON DELETE CASCADE,
    CONSTRAINT fk_route_tour_tour FOREIGN KEY (tour_id)
        REFERENCES tour (id) ON DELETE CASCADE
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS review (
    id BIGINT NOT NULL AUTO_INCREMENT,
    rating TINYINT UNSIGNED NOT NULL,
    review_text TEXT NOT NULL,
    review_date DATE NOT NULL,
    route_id BIGINT NOT NULL,
    user_account_id BIGINT NOT NULL,
    updated_at DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3),
    PRIMARY KEY (id),
    UNIQUE KEY uq_review_route_user (route_id, user_account_id),
    KEY idx_review_user (user_account_id),
    CONSTRAINT chk_review_rating CHECK (rating BETWEEN 1 AND 5),
    CONSTRAINT fk_review_route FOREIGN KEY (route_id)
        REFERENCES route (id) ON DELETE CASCADE,
    CONSTRAINT fk_review_user FOREIGN KEY (user_account_id)
        REFERENCES user_account (id) ON DELETE RESTRICT
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS audit_log (
    id BIGINT NOT NULL AUTO_INCREMENT,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    user_account_id BIGINT NULL,
    action VARCHAR(50) NOT NULL,
    object VARCHAR(150) NULL,
    result VARCHAR(10) NOT NULL,
    details TEXT NULL,
    PRIMARY KEY (id),
    KEY idx_audit_created_at (created_at),
    KEY idx_audit_user_action (user_account_id, action, result),
    KEY idx_audit_user_date (user_account_id, created_at),
    CONSTRAINT chk_audit_result CHECK (result IN ('Успех', 'Ошибка')),
    CONSTRAINT fk_audit_user FOREIGN KEY (user_account_id)
        REFERENCES user_account (id) ON DELETE SET NULL
) ENGINE=InnoDB;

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

-- Сводка отзывов маршрута (миграция 2026_12_14): триггеры пересчитывают rating_avg и rating_count.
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
