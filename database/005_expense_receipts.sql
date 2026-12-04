CREATE TABLE IF NOT EXISTS expense_receipts (
    id BIGINT NOT NULL AUTO_INCREMENT,
    expense_id BIGINT NOT NULL,
    file_name VARCHAR(1000) NOT NULL,
    media_type VARCHAR(1000) NOT NULL,
    size_bytes BIGINT NOT NULL,
    sha256 CHAR(64) NOT NULL,
    uploader VARCHAR(1000) NOT NULL,
    created_at VARCHAR(1000) NOT NULL,
    content LONGBLOB NOT NULL,
    PRIMARY KEY (id),
    UNIQUE (expense_id, sha256),
    FOREIGN KEY (expense_id) REFERENCES project_expenses(id) ON DELETE RESTRICT ON UPDATE RESTRICT,
    CHECK (media_type IN ('application/pdf','image/jpeg','image/png')),
    CHECK (size_bytes BETWEEN 1 AND 10000000),
    CHECK (CHAR_LENGTH(sha256)=64),
    CHECK (OCTET_LENGTH(content)=size_bytes)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin;
