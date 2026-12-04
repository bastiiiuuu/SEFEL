CREATE TABLE IF NOT EXISTS price_reference_history (
    id BIGINT NOT NULL AUTO_INCREMENT,
    resource_id BIGINT NOT NULL,
    source VARCHAR(1000) NOT NULL,
    product_id VARCHAR(1000) NOT NULL,
    sku_id VARCHAR(1000) NOT NULL,
    url VARCHAR(1000) NOT NULL,
    package_quantity VARCHAR(1000) NOT NULL,
    package_unit VARCHAR(1000) NOT NULL,
    target_unit VARCHAR(1000) NOT NULL,
    price_clp BIGINT NOT NULL,
    normalized_unit_price VARCHAR(1000) NOT NULL,
    observed_at VARCHAR(1000) NOT NULL,
    PRIMARY KEY (id),
    FOREIGN KEY (resource_id) REFERENCES resources(id) ON DELETE RESTRICT ON UPDATE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin;
