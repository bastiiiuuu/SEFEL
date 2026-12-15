-- Asociación informativa: no cambia el presupuesto base ni sus importes.
CREATE TABLE IF NOT EXISTS project_budget_links (
    project_id BIGINT NOT NULL,
    budget_id BIGINT NOT NULL,
    PRIMARY KEY (project_id, budget_id),
    UNIQUE KEY project_budget_links_budget (budget_id),
    FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE RESTRICT ON UPDATE RESTRICT,
    FOREIGN KEY (budget_id) REFERENCES budgets(id) ON DELETE RESTRICT ON UPDATE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin;
