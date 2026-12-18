-- =====================================================
-- SEFEL 2.0 - Esquema MariaDB v6 Oficial y Limpio
-- Generado sin datos de demostracion
-- Compatible con Python API 1.8.0-rc2
-- =====================================================

-- Seleccionar explícitamente una base vacía y aislada al invocar el cliente MariaDB.

SET FOREIGN_KEY_CHECKS = 0;

CREATE TABLE `apu_catalog` (`id` BIGINT NOT NULL AUTO_INCREMENT,`code` VARCHAR(60) NOT NULL,`name` VARCHAR(180) NOT NULL,`unit` VARCHAR(60) NOT NULL,`active` BIGINT NOT NULL,PRIMARY KEY (`id`),UNIQUE (`code`),CHECK (active IN (0,1))) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin;

CREATE TABLE `apu_components` (`apu_id` BIGINT NOT NULL,`resource_id` BIGINT NOT NULL,`consumption` VARCHAR(1000) NOT NULL,PRIMARY KEY (`apu_id`,`resource_id`),CHECK (`consumption` REGEXP '^[0-9]+([.][0-9]+)?$' AND CAST(`consumption` AS DECIMAL(30,8))>0)) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin;

CREATE TABLE `apus` (`id` BIGINT NOT NULL AUTO_INCREMENT,`item_id` BIGINT NOT NULL,PRIMARY KEY (`id`),UNIQUE (`item_id`)) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin;

CREATE TABLE `audit` (`id` BIGINT NOT NULL AUTO_INCREMENT,`at` VARCHAR(1000) NOT NULL,`account` VARCHAR(1000) NOT NULL,`device` VARCHAR(1000) NOT NULL,`origin` VARCHAR(1000) NOT NULL,`app` VARCHAR(1000) NOT NULL,`event` VARCHAR(1000) NOT NULL,`result` VARCHAR(1000) NOT NULL,`detail` VARCHAR(1000) NOT NULL,PRIMARY KEY (`id`)) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin;

CREATE TABLE `budget_lines` (`id` BIGINT NOT NULL AUTO_INCREMENT,`budget_id` BIGINT NOT NULL,`item_id` BIGINT NOT NULL,`code` VARCHAR(60) NOT NULL,`name` VARCHAR(180) NOT NULL,`unit` VARCHAR(60) NOT NULL,`quantity` VARCHAR(1000) NOT NULL,`unit_price` VARCHAR(1000) NOT NULL,`breakdown` LONGTEXT NOT NULL,PRIMARY KEY (`id`),UNIQUE (`budget_id`,`item_id`),CHECK (`unit_price` REGEXP '^[0-9]+([.][0-9]+)?$' AND CAST(`unit_price` AS DECIMAL(30,8))>=0),CHECK (`quantity` REGEXP '^[0-9]+([.][0-9]+)?$' AND CAST(`quantity` AS DECIMAL(30,8))>0)) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin;

CREATE TABLE `budgets` (`id` BIGINT NOT NULL AUTO_INCREMENT,`code` VARCHAR(60) NOT NULL,`date` VARCHAR(1000) NOT NULL,`project` VARCHAR(1000) NOT NULL,`client` VARCHAR(1000) NOT NULL,`status` VARCHAR(60) NOT NULL,`issued_at` VARCHAR(1000),`client_id` BIGINT,`client_snapshot` LONGTEXT NOT NULL DEFAULT '{}',`sale_gross_override` VARCHAR(1000),`sale_overhead` VARCHAR(1000),`sale_pricing_snapshot` VARCHAR(1000),PRIMARY KEY (`id`),UNIQUE (`code`),CHECK (status IN ('En elaboración','Emitido'))) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin;

CREATE TABLE `company` (`id` BIGINT NOT NULL AUTO_INCREMENT,`name` VARCHAR(180) NOT NULL,`tax_id` VARCHAR(1000) NOT NULL DEFAULT '',`email` VARCHAR(1000) NOT NULL DEFAULT '',`phone` VARCHAR(1000) NOT NULL DEFAULT '',`address` VARCHAR(1000) NOT NULL DEFAULT '',PRIMARY KEY (`id`)) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin;

CREATE TABLE `components` (`apu_id` BIGINT NOT NULL,`resource_id` BIGINT NOT NULL,`consumption` VARCHAR(1000) NOT NULL,PRIMARY KEY (`apu_id`,`resource_id`),CHECK (`consumption` REGEXP '^[0-9]+([.][0-9]+)?$' AND CAST(`consumption` AS DECIMAL(30,8))>0)) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin;

CREATE TABLE `contacts` (`id` BIGINT NOT NULL AUTO_INCREMENT,`kind` VARCHAR(60) NOT NULL,`code` VARCHAR(60) NOT NULL,`name` VARCHAR(180) NOT NULL,`tax_id` VARCHAR(1000) NOT NULL DEFAULT '',`email` VARCHAR(1000) NOT NULL DEFAULT '',`phone` VARCHAR(1000) NOT NULL DEFAULT '',`address` VARCHAR(1000) NOT NULL DEFAULT '',`active` BIGINT NOT NULL,PRIMARY KEY (`id`),UNIQUE (`kind`,`code`),CHECK (active IN (0,1))) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin;

CREATE TABLE `customer_documents` (`budget_id` BIGINT NOT NULL AUTO_INCREMENT,`content` LONGBLOB NOT NULL,`sha256` VARCHAR(1000) NOT NULL,`created_at` VARCHAR(1000) NOT NULL,PRIMARY KEY (`budget_id`)) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin;

CREATE TABLE `expense_commitments` (`expense_id` BIGINT NOT NULL AUTO_INCREMENT,`commitment_id` BIGINT NOT NULL,PRIMARY KEY (`expense_id`)) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin;

CREATE TABLE `issued_totals` (`line_id` BIGINT NOT NULL AUTO_INCREMENT,`subtotal` VARCHAR(1000) NOT NULL,PRIMARY KEY (`line_id`)) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin;

CREATE TABLE `item_apus` (`item_id` BIGINT NOT NULL,`apu_id` BIGINT NOT NULL,`factor` VARCHAR(1000) NOT NULL,PRIMARY KEY (`item_id`,`apu_id`)) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin;

CREATE TABLE `items` (`id` BIGINT NOT NULL AUTO_INCREMENT,`code` VARCHAR(60) NOT NULL,`name` VARCHAR(180) NOT NULL,`description` VARCHAR(1000) NOT NULL,`unit` VARCHAR(60) NOT NULL,`active` BIGINT NOT NULL,PRIMARY KEY (`id`),UNIQUE (`code`),CHECK (active IN (0,1))) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin;

CREATE TABLE `project_allocations` (`project_id` BIGINT NOT NULL,`category` VARCHAR(60) NOT NULL,`amount` VARCHAR(1000) NOT NULL,PRIMARY KEY (`project_id`,`category`),CHECK (category IN ('Material','Mano de obra','Equipo','Herramienta')),CHECK (`amount` REGEXP '^[0-9]+([.][0-9]+)?$' AND CAST(`amount` AS DECIMAL(30,8))>=0)) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin;

CREATE TABLE `project_commitments` (`id` BIGINT NOT NULL AUTO_INCREMENT,`project_id` BIGINT NOT NULL,`category` VARCHAR(60) NOT NULL,`description` VARCHAR(1000) NOT NULL,`amount` VARCHAR(1000) NOT NULL,`account` VARCHAR(1000) NOT NULL,`created_at` VARCHAR(1000) NOT NULL,`closed_reason` VARCHAR(1000),`closed_at` VARCHAR(1000),PRIMARY KEY (`id`),CHECK (category IN ('Material','Mano de obra','Equipo','Herramienta')),CHECK (`amount` REGEXP '^[0-9]+([.][0-9]+)?$' AND CAST(`amount` AS DECIMAL(30,8))>=0)) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin;

CREATE TABLE `project_expenses` (`id` BIGINT NOT NULL AUTO_INCREMENT,`project_id` BIGINT NOT NULL,`category` VARCHAR(60) NOT NULL,`date` VARCHAR(1000) NOT NULL,`description` VARCHAR(1000) NOT NULL,`reference` VARCHAR(1000) NOT NULL,`amount` VARCHAR(1000) NOT NULL,`account` VARCHAR(1000) NOT NULL,`created_at` VARCHAR(1000) NOT NULL,`void_reason` VARCHAR(1000),`voided_at` VARCHAR(1000),PRIMARY KEY (`id`),CHECK (category IN ('Material','Mano de obra','Equipo','Herramienta')),CHECK (`amount` REGEXP '^[0-9]+([.][0-9]+)?$' AND CAST(`amount` AS DECIMAL(30,8))>0)) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin;

CREATE TABLE `projects` (`id` BIGINT NOT NULL AUTO_INCREMENT,`budget_id` BIGINT NOT NULL,`state` VARCHAR(60) NOT NULL,`updated_at` VARCHAR(1000) NOT NULL,PRIMARY KEY (`id`),UNIQUE (`budget_id`),CHECK (state IN ('Enviado a cliente','Proyecto Aprobado','Proyecto en Ejecución','Proyecto Finalizado'))) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin;

CREATE TABLE `resources` (`id` BIGINT NOT NULL AUTO_INCREMENT,`code` VARCHAR(60) NOT NULL,`name` VARCHAR(180) NOT NULL,`category` VARCHAR(60) NOT NULL,`unit` VARCHAR(60) NOT NULL,`price` VARCHAR(1000) NOT NULL,`active` BIGINT NOT NULL,`supplier_id` BIGINT,PRIMARY KEY (`id`),UNIQUE (`code`),CHECK (active IN (0,1)),CHECK (category IN ('Material','Mano de obra','Equipo','Herramienta')),CHECK (`price` REGEXP '^[0-9]+([.][0-9]+)?$' AND CAST(`price` AS DECIMAL(30,8))>=0)) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin;

CREATE TABLE `users` (`name` VARCHAR(180) NOT NULL,`salt` VARBINARY(128) NOT NULL,`digest` VARBINARY(128) NOT NULL,`iterations` BIGINT NOT NULL,`failures` BIGINT NOT NULL DEFAULT 0,`locked_until` DOUBLE NOT NULL DEFAULT 0,`role` VARCHAR(60) NOT NULL DEFAULT 'Cargo Mayor',PRIMARY KEY (`name`),CHECK (role IN ('Administrador','Cargo Mayor','Jefe de Terreno'))) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin;

ALTER TABLE `apu_components` ADD FOREIGN KEY (`resource_id`) REFERENCES `resources` (`id`) ON DELETE RESTRICT ON UPDATE RESTRICT;

ALTER TABLE `apu_components` ADD FOREIGN KEY (`apu_id`) REFERENCES `apu_catalog` (`id`) ON DELETE RESTRICT ON UPDATE RESTRICT;

ALTER TABLE `apus` ADD FOREIGN KEY (`item_id`) REFERENCES `items` (`id`) ON DELETE RESTRICT ON UPDATE RESTRICT;

ALTER TABLE `budget_lines` ADD FOREIGN KEY (`item_id`) REFERENCES `items` (`id`) ON DELETE RESTRICT ON UPDATE RESTRICT;

ALTER TABLE `budget_lines` ADD FOREIGN KEY (`budget_id`) REFERENCES `budgets` (`id`) ON DELETE RESTRICT ON UPDATE RESTRICT;

ALTER TABLE `budgets` ADD FOREIGN KEY (`client_id`) REFERENCES `contacts` (`id`) ON DELETE RESTRICT ON UPDATE RESTRICT;

ALTER TABLE `components` ADD FOREIGN KEY (`resource_id`) REFERENCES `resources` (`id`) ON DELETE RESTRICT ON UPDATE RESTRICT;

ALTER TABLE `components` ADD FOREIGN KEY (`apu_id`) REFERENCES `apus` (`id`) ON DELETE RESTRICT ON UPDATE RESTRICT;

ALTER TABLE `customer_documents` ADD FOREIGN KEY (`budget_id`) REFERENCES `budgets` (`id`) ON DELETE RESTRICT ON UPDATE RESTRICT;

ALTER TABLE `expense_commitments` ADD FOREIGN KEY (`commitment_id`) REFERENCES `project_commitments` (`id`) ON DELETE RESTRICT ON UPDATE RESTRICT;

ALTER TABLE `expense_commitments` ADD FOREIGN KEY (`expense_id`) REFERENCES `project_expenses` (`id`) ON DELETE RESTRICT ON UPDATE RESTRICT;

ALTER TABLE `issued_totals` ADD FOREIGN KEY (`line_id`) REFERENCES `budget_lines` (`id`) ON DELETE RESTRICT ON UPDATE RESTRICT;

ALTER TABLE `item_apus` ADD FOREIGN KEY (`apu_id`) REFERENCES `apu_catalog` (`id`) ON DELETE RESTRICT ON UPDATE RESTRICT;

ALTER TABLE `item_apus` ADD FOREIGN KEY (`item_id`) REFERENCES `items` (`id`) ON DELETE RESTRICT ON UPDATE RESTRICT;

ALTER TABLE `project_allocations` ADD FOREIGN KEY (`project_id`) REFERENCES `projects` (`id`) ON DELETE RESTRICT ON UPDATE RESTRICT;

ALTER TABLE `project_commitments` ADD FOREIGN KEY (`project_id`) REFERENCES `projects` (`id`) ON DELETE RESTRICT ON UPDATE RESTRICT;

ALTER TABLE `project_expenses` ADD FOREIGN KEY (`project_id`) REFERENCES `projects` (`id`) ON DELETE RESTRICT ON UPDATE RESTRICT;

ALTER TABLE `projects` ADD FOREIGN KEY (`budget_id`) REFERENCES `budgets` (`id`) ON DELETE RESTRICT ON UPDATE RESTRICT;

ALTER TABLE `resources` ADD FOREIGN KEY (`supplier_id`) REFERENCES `contacts` (`id`) ON DELETE RESTRICT ON UPDATE RESTRICT;

CREATE TABLE IF NOT EXISTS sefel_metadata (
  schema_version INT PRIMARY KEY
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin;
INSERT INTO sefel_metadata VALUES (6) ON DUPLICATE KEY UPDATE schema_version=6;

DELIMITER //
CREATE TRIGGER protect_budgets_update BEFORE UPDATE ON budgets FOR EACH ROW BEGIN IF OLD.status='Emitido' THEN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='Documento emitido protegido'; END IF; END //
CREATE TRIGGER protect_budgets_delete BEFORE DELETE ON budgets FOR EACH ROW BEGIN IF OLD.status='Emitido' THEN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='Documento emitido protegido'; END IF; END //
CREATE TRIGGER protect_lines_insert BEFORE INSERT ON budget_lines FOR EACH ROW BEGIN IF (SELECT status FROM budgets WHERE id=NEW.budget_id)='Emitido' THEN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='Documento emitido protegido'; END IF; END //
CREATE TRIGGER protect_lines_update BEFORE UPDATE ON budget_lines FOR EACH ROW BEGIN IF (SELECT status FROM budgets WHERE id=OLD.budget_id)='Emitido' OR (SELECT status FROM budgets WHERE id=NEW.budget_id)='Emitido' THEN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='Documento emitido protegido'; END IF; END //
CREATE TRIGGER protect_lines_delete BEFORE DELETE ON budget_lines FOR EACH ROW BEGIN IF (SELECT status FROM budgets WHERE id=OLD.budget_id)='Emitido' THEN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='Documento emitido protegido'; END IF; END //
CREATE TRIGGER protect_pdf_update BEFORE UPDATE ON customer_documents FOR EACH ROW BEGIN IF TRUE THEN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='Documento emitido protegido'; END IF; END //
CREATE TRIGGER protect_pdf_delete BEFORE DELETE ON customer_documents FOR EACH ROW BEGIN IF TRUE THEN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='Documento emitido protegido'; END IF; END //
CREATE TRIGGER protect_frozen_update BEFORE UPDATE ON issued_totals FOR EACH ROW BEGIN IF TRUE THEN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='Documento emitido protegido'; END IF; END //
CREATE TRIGGER protect_frozen_delete BEFORE DELETE ON issued_totals FOR EACH ROW BEGIN IF TRUE THEN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='Documento emitido protegido'; END IF; END //
CREATE TRIGGER protect_frozen_insert BEFORE INSERT ON issued_totals FOR EACH ROW BEGIN IF (SELECT b.status FROM budget_lines l JOIN budgets b ON b.id=l.budget_id WHERE l.id=NEW.line_id)='Emitido' THEN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='Documento emitido protegido'; END IF; END //
DELIMITER ;

SET FOREIGN_KEY_CHECKS = 1;

-- Extensión de identidad para una base SEFEL de esquema 6. Aplicar una vez, con el servicio detenido y respaldo previo.
CREATE TABLE `installation_owner` (`id` BIGINT NOT NULL,`account` VARCHAR(180) NOT NULL,`auth_epoch` BIGINT NOT NULL DEFAULT 0,PRIMARY KEY (`id`),UNIQUE (`account`),CHECK (id=1)) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin;
CREATE TABLE `worker_enrollment` (`id` BIGINT NOT NULL AUTO_INCREMENT,`rut` VARCHAR(60) NOT NULL,`state` VARCHAR(60) NOT NULL,`invite_hash` VARBINARY(128),`expires` DOUBLE NOT NULL,`first_name` VARCHAR(1000),`last_name` VARCHAR(1000),`email` VARCHAR(1000),`password_salt` VARBINARY(128),`password_digest` VARBINARY(128),`iterations` BIGINT,`account` VARCHAR(180),`auth_epoch` BIGINT NOT NULL DEFAULT 0,`authorized_by` VARCHAR(1000) NOT NULL,`created_at` VARCHAR(1000) NOT NULL,PRIMARY KEY (`id`),UNIQUE (`account`),UNIQUE (`rut`),CHECK (state IN ('authorized','pending','active','disabled','revoked','rejected'))) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin;
ALTER TABLE `installation_owner` ADD FOREIGN KEY (`account`) REFERENCES `users` (`name`) ON DELETE RESTRICT ON UPDATE RESTRICT;
ALTER TABLE `worker_enrollment` ADD FOREIGN KEY (`account`) REFERENCES `users` (`name`) ON DELETE RESTRICT ON UPDATE RESTRICT;
