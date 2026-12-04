CREATE TABLE IF NOT EXISTS expense_reviews (
    expense_id BIGINT NOT NULL,
    status VARCHAR(60) NOT NULL,
    reviewed_by VARCHAR(1000),
    reviewed_at VARCHAR(1000),
    reason VARCHAR(1000) NOT NULL DEFAULT '',
    PRIMARY KEY (expense_id),
    FOREIGN KEY (expense_id) REFERENCES project_expenses(id) ON DELETE RESTRICT ON UPDATE RESTRICT,
    CHECK ((status='pendiente' AND reviewed_by IS NULL AND reviewed_at IS NULL AND reason='')
        OR (status IN ('aprobado','rechazado') AND reviewed_by IS NOT NULL AND reviewed_at IS NOT NULL
            AND (status='aprobado' OR CHAR_LENGTH(reason)>0)))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin;

DELIMITER //
CREATE TRIGGER IF NOT EXISTS keep_expense_review_update BEFORE UPDATE ON expense_reviews
FOR EACH ROW
BEGIN
    IF OLD.status<>'pendiente' OR NEW.status='pendiente' OR NEW.expense_id<>OLD.expense_id THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='Historial de revisión de gasto inmutable';
    END IF;
END //
DELIMITER ;

CREATE TRIGGER IF NOT EXISTS keep_expense_review_delete BEFORE DELETE ON expense_reviews
FOR EACH ROW
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='Historial de revisión de gasto inmutable';
