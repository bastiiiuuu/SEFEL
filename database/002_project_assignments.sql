CREATE TABLE IF NOT EXISTS project_assignments (
    project_id BIGINT NOT NULL,
    account VARCHAR(180) NOT NULL,
    PRIMARY KEY (project_id, account),
    FOREIGN KEY (project_id) REFERENCES projects(id),
    FOREIGN KEY (account) REFERENCES users(name)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin;
