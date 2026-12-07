USE legends_parma;

ALTER TABLE user_account
    ADD CONSTRAINT chk_user_account_role
        CHECK (role IN ('Пользователь', 'Администратор'));

ALTER TABLE route
    ADD CONSTRAINT chk_route_type
        CHECK (route_type IN ('Пеший', 'Водный', 'Горный')),
    ADD CONSTRAINT chk_route_distance
        CHECK (distance_km > 0),
    ADD CONSTRAINT chk_route_duration
        CHECK (duration_h > 0),
    ADD CONSTRAINT chk_route_deleted_at
        CHECK (
            is_deleted IN (0, 1)
            AND (
                (is_deleted = 0 AND deleted_at IS NULL)
                OR (is_deleted = 1 AND deleted_at IS NOT NULL)
            )
        );

ALTER TABLE point
    ADD CONSTRAINT chk_point_latitude
        CHECK (latitude BETWEEN -90 AND 90),
    ADD CONSTRAINT chk_point_longitude
        CHECK (longitude BETWEEN -180 AND 180),
    ADD CONSTRAINT chk_point_altitude
        CHECK (altitude_m >= 0);

ALTER TABLE tour
    ADD CONSTRAINT chk_tour_dates
        CHECK (end_date >= start_date);

ALTER TABLE review
    ADD CONSTRAINT chk_review_rating
        CHECK (rating BETWEEN 1 AND 5);

ALTER TABLE audit_log
    ADD CONSTRAINT chk_audit_result
        CHECK (result IN ('Успех', 'Ошибка'));
