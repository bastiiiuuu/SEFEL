CREATE TABLE IF NOT EXISTS supplier_price_offers (
    id BIGINT NOT NULL AUTO_INCREMENT,
    resource_id BIGINT NOT NULL,
    supplier_id BIGINT NOT NULL,
    supplier_name VARCHAR(1000) NOT NULL,
    sku VARCHAR(1000) NOT NULL,
    source VARCHAR(1000) NOT NULL,
    observed_on CHAR(10) NOT NULL,
    package_quantity VARCHAR(1000) NOT NULL,
    package_unit VARCHAR(1000) NOT NULL,
    published_price VARCHAR(1000) NOT NULL,
    currency VARCHAR(1000) NOT NULL,
    price_basis VARCHAR(1000) NOT NULL,
    terms VARCHAR(1000) NOT NULL,
    recorded_at VARCHAR(1000) NOT NULL,
    recorded_by VARCHAR(1000) NOT NULL,
    PRIMARY KEY (id),
    KEY supplier_offer_history (resource_id, observed_on, id),
    FOREIGN KEY (resource_id) REFERENCES resources(id) ON DELETE RESTRICT ON UPDATE RESTRICT,
    FOREIGN KEY (supplier_id) REFERENCES contacts(id) ON DELETE RESTRICT ON UPDATE RESTRICT,
    CHECK (package_quantity REGEXP '^[0-9]+([.][0-9]+)?$' AND CAST(package_quantity AS DECIMAL(30,8))>0),
    CHECK (published_price REGEXP '^[0-9]+([.][0-9]+)?$' AND CAST(published_price AS DECIMAL(30,8))>0),
    CHECK (CHAR_LENGTH(currency)=3),
    CHECK (price_basis IN ('neto','total','sin_confirmar'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin;

CREATE TABLE IF NOT EXISTS resource_price_changes (
    id BIGINT NOT NULL AUTO_INCREMENT,
    resource_id BIGINT NOT NULL,
    offer_id BIGINT,
    old_price VARCHAR(1000) NOT NULL,
    new_price VARCHAR(1000) NOT NULL,
    old_unit VARCHAR(1000) NOT NULL,
    new_unit VARCHAR(1000) NOT NULL,
    previous_supplier_id BIGINT,
    supplier_id BIGINT,
    supplier_name VARCHAR(1000) NOT NULL,
    source VARCHAR(1000) NOT NULL,
    reason VARCHAR(1000) NOT NULL,
    changed_at VARCHAR(1000) NOT NULL,
    changed_by VARCHAR(1000) NOT NULL,
    PRIMARY KEY (id),
    KEY resource_price_history (resource_id, id),
    FOREIGN KEY (resource_id) REFERENCES resources(id) ON DELETE RESTRICT ON UPDATE RESTRICT,
    FOREIGN KEY (offer_id) REFERENCES supplier_price_offers(id) ON DELETE RESTRICT ON UPDATE RESTRICT,
    FOREIGN KEY (previous_supplier_id) REFERENCES contacts(id) ON DELETE RESTRICT ON UPDATE RESTRICT,
    FOREIGN KEY (supplier_id) REFERENCES contacts(id) ON DELETE RESTRICT ON UPDATE RESTRICT,
    CHECK (old_price REGEXP '^[0-9]+([.][0-9]+)?$' AND CAST(old_price AS DECIMAL(30,8))>=0),
    CHECK (new_price REGEXP '^[0-9]+([.][0-9]+)?$' AND CAST(new_price AS DECIMAL(30,8))>=0)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin;

CREATE TRIGGER IF NOT EXISTS keep_supplier_price_offers_update BEFORE UPDATE ON supplier_price_offers FOR EACH ROW
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='Historial de precios inmutable';

CREATE TRIGGER IF NOT EXISTS keep_supplier_price_offers_delete BEFORE DELETE ON supplier_price_offers FOR EACH ROW
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='Historial de precios inmutable';

CREATE TRIGGER IF NOT EXISTS keep_resource_price_changes_update BEFORE UPDATE ON resource_price_changes FOR EACH ROW
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='Historial de precios inmutable';

CREATE TRIGGER IF NOT EXISTS keep_resource_price_changes_delete BEFORE DELETE ON resource_price_changes FOR EACH ROW
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='Historial de precios inmutable';
