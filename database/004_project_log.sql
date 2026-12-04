CREATE TABLE IF NOT EXISTS project_log_entries (
    id BIGINT NOT NULL AUTO_INCREMENT,
    project_id BIGINT NOT NULL,
    author VARCHAR(1000) NOT NULL,
    created_at VARCHAR(1000) NOT NULL,
    body VARCHAR(1000) NOT NULL,
    PRIMARY KEY (id),
    KEY project_log_history (project_id, id),
    FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE RESTRICT ON UPDATE RESTRICT,
    CHECK (CHAR_LENGTH(body) BETWEEN 1 AND 1000)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin;

CREATE TRIGGER IF NOT EXISTS keep_project_log_update BEFORE UPDATE ON project_log_entries FOR EACH ROW
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='Entrada de bitácora inmutable';

CREATE TRIGGER IF NOT EXISTS keep_project_log_delete BEFORE DELETE ON project_log_entries FOR EACH ROW
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='Entrada de bitácora inmutable';
