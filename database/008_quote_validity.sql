CREATE TABLE IF NOT EXISTS quote_validity_settings (
    id BIGINT NOT NULL,
    days BIGINT NOT NULL,
    PRIMARY KEY (id),
    CHECK (id=1),
    CHECK (days>0)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin;

CREATE TABLE IF NOT EXISTS budget_quote_validity (
    budget_id BIGINT NOT NULL,
    days BIGINT NOT NULL,
    valid_from CHAR(10) NOT NULL,
    valid_until CHAR(10) NOT NULL,
    PRIMARY KEY (budget_id),
    KEY budget_quote_expiry (valid_until, budget_id),
    FOREIGN KEY (budget_id) REFERENCES budgets(id) ON DELETE RESTRICT ON UPDATE RESTRICT,
    CHECK (days>0),
    CHECK (valid_from <= valid_until)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin;

CREATE TRIGGER IF NOT EXISTS protect_validity_update BEFORE UPDATE ON budget_quote_validity FOR EACH ROW
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='Documento emitido protegido';

CREATE TRIGGER IF NOT EXISTS protect_validity_delete BEFORE DELETE ON budget_quote_validity FOR EACH ROW
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='Documento emitido protegido';
