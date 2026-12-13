-- Avances registrados explícitamente y conservar historial aunque se corrija un porcentaje.
CREATE TABLE IF NOT EXISTS project_progress_entries (
    id BIGINT NOT NULL AUTO_INCREMENT PRIMARY KEY,
    project_id BIGINT NOT NULL,
    budget_line_id BIGINT NOT NULL,
    account VARCHAR(1000) NULL,
    created_at VARCHAR(1000) NOT NULL,
    progress VARCHAR(1000) NOT NULL,
    observation VARCHAR(1000) NOT NULL DEFAULT '',
    KEY project_progress_history (project_id, budget_line_id, id),
    FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE RESTRICT ON UPDATE RESTRICT,
    FOREIGN KEY (budget_line_id) REFERENCES budget_lines(id) ON DELETE RESTRICT ON UPDATE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin;
CREATE TRIGGER IF NOT EXISTS keep_project_progress_update BEFORE UPDATE ON project_progress_entries FOR EACH ROW
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='Avance físico inmutable';
CREATE TRIGGER IF NOT EXISTS keep_project_progress_delete BEFORE DELETE ON project_progress_entries FOR EACH ROW
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='Avance físico inmutable';
