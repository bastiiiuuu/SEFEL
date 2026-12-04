CREATE TABLE IF NOT EXISTS financial_idempotency (
    account VARCHAR(180) NOT NULL,
    operation VARCHAR(60) NOT NULL,
    key_sha256 CHAR(64) NOT NULL,
    request_sha256 CHAR(64) NOT NULL,
    project_id BIGINT NOT NULL,
    result_id BIGINT NOT NULL,
    created_at VARCHAR(1000) NOT NULL,
    PRIMARY KEY (account, operation, key_sha256),
    FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE RESTRICT ON UPDATE RESTRICT,
    CHECK (operation IN ('add_expense','add_commitment')),
    CHECK (CHAR_LENGTH(key_sha256)=64),
    CHECK (CHAR_LENGTH(request_sha256)=64),
    CHECK (result_id>0)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin;
