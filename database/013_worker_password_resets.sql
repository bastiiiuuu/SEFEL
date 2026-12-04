-- Estado temporal de autenticación para MariaDB. El respaldo lógico del dominio excluye esta tabla.
CREATE TABLE IF NOT EXISTS worker_password_resets (
    worker_id BIGINT NOT NULL,
    code_digest BINARY(32) NOT NULL,
    expires_at BIGINT NOT NULL,
    issued_epoch BIGINT NOT NULL,
    PRIMARY KEY (worker_id),
    UNIQUE (code_digest),
    FOREIGN KEY (worker_id) REFERENCES worker_enrollment(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin;
