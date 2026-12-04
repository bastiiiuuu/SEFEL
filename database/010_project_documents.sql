CREATE TABLE IF NOT EXISTS project_documents (
    id BIGINT NOT NULL AUTO_INCREMENT,
    project_id BIGINT NOT NULL,
    file_name VARCHAR(1000) NOT NULL,
    media_type VARCHAR(1000) NOT NULL,
    size_bytes BIGINT NOT NULL,
    sha256 CHAR(64) NOT NULL,
    uploader VARCHAR(1000) NOT NULL,
    created_at VARCHAR(1000) NOT NULL,
    PRIMARY KEY (id),
    UNIQUE (project_id, sha256),
    FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE RESTRICT ON UPDATE RESTRICT,
    CHECK (media_type IN ('application/pdf','image/jpeg','image/png')),
    CHECK (size_bytes BETWEEN 1 AND 10000000),
    CHECK (CHAR_LENGTH(sha256)=64)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin;

CREATE TABLE IF NOT EXISTS project_document_chunks (
    document_id BIGINT NOT NULL,
    part_number BIGINT NOT NULL,
    content LONGBLOB NOT NULL,
    PRIMARY KEY (document_id, part_number),
    FOREIGN KEY (document_id) REFERENCES project_documents(id) ON DELETE RESTRICT ON UPDATE RESTRICT,
    CHECK (part_number BETWEEN 0 AND 38),
    CHECK (OCTET_LENGTH(content) BETWEEN 1 AND 262144)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin;
