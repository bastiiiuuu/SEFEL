CREATE TABLE IF NOT EXISTS budget_revisions (
    budget_id BIGINT NOT NULL,
    parent_id BIGINT NOT NULL,
    root_id BIGINT NOT NULL,
    created_at VARCHAR(1000) NOT NULL,
    created_by VARCHAR(1000) NOT NULL,
    PRIMARY KEY (budget_id),
    KEY budget_revision_family (root_id, budget_id),
    FOREIGN KEY (budget_id) REFERENCES budgets(id) ON DELETE RESTRICT ON UPDATE RESTRICT,
    FOREIGN KEY (parent_id) REFERENCES budgets(id) ON DELETE RESTRICT ON UPDATE RESTRICT,
    FOREIGN KEY (root_id) REFERENCES budgets(id) ON DELETE RESTRICT ON UPDATE RESTRICT,
    CHECK (root_id <= parent_id AND parent_id < budget_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin;

CREATE TRIGGER IF NOT EXISTS protect_revision_update BEFORE UPDATE ON budget_revisions FOR EACH ROW
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='Documento emitido protegido';

CREATE TRIGGER IF NOT EXISTS protect_revision_delete BEFORE DELETE ON budget_revisions FOR EACH ROW
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='Documento emitido protegido';
