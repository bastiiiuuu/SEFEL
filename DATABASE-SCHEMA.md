# DATABASE-SCHEMA.md — Esquema MariaDB SEFEL (v6)

## Aclaración de estabilización final

Sin cambios DDL. Se mantienen esquema 6, valores decimales textuales exactos y diez triggers de protección. La referencia ejecutable canónica es `backend/schema/mariadb-schema6.sql` y `mariadb-protection-triggers.sql`, derivada de los módulos Python; los fragmentos históricos de este documento no son un instalador. Las sesiones API residen en SQLite de estado separada, no en las tablas empresariales MariaDB. El snapshot programado completo de dominio conserva cuentas; el respaldo empresarial RPC las elimina (ver RESTORE-RUNBOOK.md).

Precio/cantidad admiten 4 decimales; consumo/factor 6; finales 2. No existe campo independiente de rendimiento. La propuesta de evitar redondeo intermedio requiere acuerdo A/B (D-01 en INTEGRATION-ACCEPTANCE.md), sin modificar emitidos ni migrar sus importes. La marca 6 no prueba compatibilidad con una instalación desconocida; falta inventario/DDL histórico de A.

> Documentado desde `maria_store.py`, `core.py`, `academic_features.py`, `protection_triggers()`.
> **Versión de esquema**: 6 (compatible con RC5).
> Prefijo BD: `sefel_*` (ej. `sefel_prod`, `sefel_test_xxx`).

La referencia canónica ejecutable es el generador RC5 de `backend/src/maria_store.py` junto a `backend/src/core.py` y `backend/src/academic_features.py`. El DDL de `backend/schema/` reproduce ese modelo. `database/schema_v6_clean.sql` conserva la referencia histórica RC2 y se ejecuta seleccionando un destino aislado de forma explícita. Las tablas y los fragmentos de este documento sirven como inventario. Para los tipos exactos y restricciones use el generador o el DDL derivado.

En el DDL canónico los campos decimales del dominio se almacenan como cadenas exactas, habitualmente `VARCHAR(1000)`. Los `CHECK` de cast a `DECIMAL(30,8)` protegen varios importes y cantidades. Las escalas por operación se validan en Python. Esta fase no convierte columnas ni recalcula valores históricos. La SQLite de sesiones es independiente de MariaDB y del respaldo de negocio.

---

## Convenciones
- Engine: InnoDB
- Charset: `utf8mb4` / Collate: `utf8mb4_bin`
- PK: `BIGINT AUTO_INCREMENT`
- Monedas: `VARCHAR(60)` almacenando string Decimal (ej. `"22000.00"`)
- Fechas: `TEXT` ISO 8601 (`YYYY-MM-DD` o `YYYY-MM-DDTHH:mm:ssZ`)
- Booleans: `TINYINT(1)` 0/1 con `CHECK (col IN (0,1))`
- JSON: `LONGTEXT` (breakdown, client_snapshot)

---

## Tablas de Negocio

### `company`
```sql
CREATE TABLE `company` (
  `id` BIGINT PRIMARY KEY CHECK (id = 1),
  `name` VARCHAR(180) NOT NULL,
  `tax_id` VARCHAR(60) NOT NULL DEFAULT '',
  `email` VARCHAR(180) NOT NULL DEFAULT '',
  `phone` VARCHAR(60) NOT NULL DEFAULT '',
  `address` VARCHAR(1000) NOT NULL DEFAULT ''
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin;
```
- Single-row table (id=1). Datos de la empresa para PDFs.

---

### `users`
```sql
CREATE TABLE `users` (
  `name` VARCHAR(60) PRIMARY KEY,
  `salt` VARBINARY(128) NOT NULL,
  `digest` VARBINARY(128) NOT NULL,
  `iterations` INT NOT NULL,
  `failures` INT NOT NULL DEFAULT 0,
  `locked_until` DOUBLE NOT NULL DEFAULT 0,
  `role` VARCHAR(60) NOT NULL DEFAULT 'Cargo Mayor'
    CHECK (role IN ('Administrador','Cargo Mayor','Jefe de Terreno'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin;
```
- PBKDF2-HMAC-SHA256 (600k iteraciones por defecto).
- `locked_unix` = timestamp UTC de expiración bloqueo (8h = 28800s).

---

### `contacts`
```sql
CREATE TABLE `contacts` (
  `id` BIGINT PRIMARY KEY AUTO_INCREMENT,
  `kind` VARCHAR(60) NOT NULL CHECK (kind IN ('Cliente','Proveedor')),
  `code` VARCHAR(60) NOT NULL,
  `name` VARCHAR(180) NOT NULL,
  `tax_id` VARCHAR(60) NOT NULL DEFAULT '',
  `email` VARCHAR(180) NOT NULL DEFAULT '',
  `phone` VARCHAR(60) NOT NULL DEFAULT '',
  `address` VARCHAR(1000) NOT NULL DEFAULT '',
  `active` TINYINT(1) NOT NULL CHECK (active IN (0,1)),
  UNIQUE KEY `uk_contacts_kind_code` (`kind`, `code`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin;

CREATE INDEX `idx_contacts_kind_active` ON `contacts` (`kind`, `active`);
```

---

### `resources`
```sql
CREATE TABLE `resources` (
---

### `items` (Partidas)
```sql
CREATE TABLE `items` (
  `id` BIGINT PRIMARY KEY AUTO_INCREMENT,
  `code` VARCHAR(60) NOT NULL UNIQUE,
  `name` VARCHAR(180) NOT NULL,
  `description` VARCHAR(1000) NOT NULL,
  `unit` VARCHAR(60) NOT NULL,
  `active` TINYINT(1) NOT NULL CHECK (active IN (0,1))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin;
```

---

### `apu_catalog` (APU independientes, reutilizables)
```sql
CREATE TABLE `apu_catalog` (
  `id` BIGINT PRIMARY KEY AUTO_INCREMENT,
  `code` VARCHAR(60) NOT NULL UNIQUE,
  `name` VARCHAR(180) NOT NULL,
  `unit` VARCHAR(60) NOT NULL,
  `active` TINYINT(1) NOT NULL CHECK (active IN (0,1))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin;
```

---

### `apu_components` (Composición de APU)
```sql
CREATE TABLE `apu_components` (
  `apu_id` BIGINT NOT NULL,
  `resource_id` BIGINT NOT NULL,
  `consumption` VARCHAR(60) NOT NULL CHECK (CAST(`consumption` AS DECIMAL(30,8)) > 0),
  PRIMARY KEY (`apu_id`, `resource_id`),
  FOREIGN KEY (`apu_id`) REFERENCES `apu_catalog`(`id`) ON DELETE RESTRICT ON UPDATE RESTRICT,
  FOREIGN KEY (`resource_id`) REFERENCES `resources`(`id`) ON DELETE RESTRICT ON UPDATE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin;

CREATE INDEX `idx_apu_components_resource` ON `apu_components` (`resource_id`);
```

---

### `item_apus` (Asociación Partida ↔ APU con factor)
```sql
CREATE TABLE `item_apus` (
  `item_id` BIGINT NOT NULL,
  `apu_id` BIGINT NOT NULL,
  `factor` VARCHAR(60) NOT NULL CHECK (CAST(`factor` AS DECIMAL(30,8)) > 0),
  PRIMARY KEY (`item_id`, `apu_id`),
  FOREIGN KEY (`item_id`) REFERENCES `items`(`id`) ON DELETE RESTRICT ON UPDATE RESTRICT,
  FOREIGN KEY (`apu_id`) REFERENCES `apu_catalog`(`id`) ON DELETE RESTRICT ON UPDATE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin;
```

---

### `budgets`
```sql
CREATE TABLE `budgets` (
  `id` BIGINT PRIMARY KEY AUTO_INCREMENT,
  `code` VARCHAR(60) NOT NULL UNIQUE,
  `date` VARCHAR(60) NOT NULL CHECK (`date` REGEXP '^[0-9]{4}-[0-9]{2}-[0-9]{2}$'),
  `project` VARCHAR(180) NOT NULL,
  `client` VARCHAR(180) NOT NULL,
  `status` VARCHAR(60) NOT NULL CHECK (status IN ('En elaboración','Emitido')),
  `issued_at` VARCHAR(60),
  `client_id` BIGINT,
  `client_snapshot` LONGTEXT NOT NULL DEFAULT '{}',
  FOREIGN KEY (`client_id`) REFERENCES `contacts`(`id`) ON DELETE RESTRICT ON UPDATE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin;

CREATE INDEX `idx_budgets_status_date` ON `budgets` (`status`, `date`);
```

---

### `budget_lines`
```sql
CREATE TABLE `budget_lines` (
  `id` BIGINT PRIMARY KEY AUTO_INCREMENT,
  `budget_id` BIGINT NOT NULL,
  `item_id` BIGINT NOT NULL,
  `code` VARCHAR(60) NOT NULL,
  `name` VARCHAR(180) NOT NULL,
  `unit` VARCHAR(60) NOT NULL,
  `quantity` VARCHAR(60) NOT NULL CHECK (CAST(`quantity` AS DECIMAL(30,8)) > 0),
  `unit_price` VARCHAR(60) NOT NULL CHECK (CAST(`unit_price` AS DECIMAL(30,8)) >= 0),
  `breakdown` LONGTEXT NOT NULL,
  FOREIGN KEY (`budget_id`) REFERENCES `budgets`(`id`) ON DELETE RESTRICT ON UPDATE RESTRICT,
  FOREIGN KEY (`item_id`) REFERENCES `items`(`id`) ON DELETE RESTRICT ON UPDATE RESTRICT,
  UNIQUE KEY `uk_budget_lines_budget_item` (`budget_id`, `item_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin;
```

---

### `issued_totals` (Snapshot inmutable de subtotales al emitir)
```sql
CREATE TABLE `issued_totals` (
  `line_id` BIGINT PRIMARY KEY,
  `subtotal` VARCHAR(60) NOT NULL CHECK (`subtotal` REGEXP '^[0-9]+([.][0-9]+)?$' AND CAST(`subtotal` AS DECIMAL(30,8)) >= 0),
  FOREIGN KEY (`line_id`) REFERENCES `budget_lines`(`id`) ON DELETE RESTRICT ON UPDATE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin;
```

---

### `customer_documents` (PDF canónico del cliente)
```sql
CREATE TABLE `customer_documents` (
  `budget_id` BIGINT PRIMARY KEY,
  `content` LONGBLOB NOT NULL,
  `sha256` VARCHAR(128) NOT NULL,
  `created_at` VARCHAR(60) NOT NULL,
  FOREIGN KEY (`budget_id`) REFERENCES `budgets`(`id`) ON DELETE RESTRICT ON UPDATE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin;
```

---

### `projects`
```sql
CREATE TABLE `projects` (
---

### `project_expenses` (Gastos reales)
```sql
CREATE TABLE `project_expenses` (
  `id` BIGINT PRIMARY KEY AUTO_INCREMENT,
  `project_id` BIGINT NOT NULL,
  `category` VARCHAR(60) NOT NULL CHECK (category IN ('Material','Mano de obra','Equipo','Herramienta')),
  `date` VARCHAR(60) NOT NULL CHECK (`date` REGEXP '^[0-9]{4}-[0-9]{2}-[0-9]{2}$'),
  `description` VARCHAR(1000) NOT NULL,
  `reference` VARCHAR(1000) NOT NULL,
  `amount` VARCHAR(60) NOT NULL CHECK (CAST(`amount` AS DECIMAL(30,8)) > 0),
  `account` VARCHAR(60) NOT NULL,
  `created_at` VARCHAR(60) NOT NULL,
  `void_reason` VARCHAR(1000),
  `voided_at` VARCHAR(60),
  FOREIGN KEY (`project_id`) REFERENCES `projects`(`id`) ON DELETE RESTRICT ON UPDATE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin;

CREATE INDEX `idx_project_expenses_project` ON `project_expenses` (`project_id`);
```

---

### `project_commitments` (Compromisos pendientes)
```sql
CREATE TABLE `project_commitments` (
  `id` BIGINT PRIMARY KEY AUTO_INCREMENT,
  `project_id` BIGINT NOT NULL,
  `category` VARCHAR(60) NOT NULL CHECK (category IN ('Material','Mano de obra','Equipo','Herramienta')),
  `description` VARCHAR(1000) NOT NULL,
  `amount` VARCHAR(60) NOT NULL CHECK (CAST(`amount` AS DECIMAL(30,8)) > 0),
  `account` VARCHAR(60) NOT NULL,
  `created_at` VARCHAR(60) NOT NULL,
  `closed_reason` VARCHAR(1000),
  `closed_at` VARCHAR(60),
  FOREIGN KEY (`project_id`) REFERENCES `projects`(`id`) ON DELETE RESTRICT ON UPDATE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin;
```

---

### `expense_commitments` (Vínculo Gasto → Compromiso)
```sql
CREATE TABLE `expense_commitments` (
  `expense_id` BIGINT PRIMARY KEY,
  `commitment_id` BIGINT NOT NULL,
  FOREIGN KEY (`expense_id`) REFERENCES `project_expenses`(`id`) ON DELETE RESTRICT ON UPDATE RESTRICT,
  FOREIGN KEY (`commitment_id`) REFERENCES `project_commitments`(`id`) ON DELETE RESTRICT ON UPDATE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin;
```

---

## Tablas de Auditoría y Seguridad

### `audit`
```sql
CREATE TABLE `audit` (
  `id` BIGINT PRIMARY KEY AUTO_INCREMENT,
  `at` VARCHAR(60) NOT NULL,
  `account` VARCHAR(60) NOT NULL,
  `device` VARCHAR(180) NOT NULL,
  `origin` VARCHAR(180) NOT NULL,
  `app` VARCHAR(180) NOT NULL,
  `event` VARCHAR(180) NOT NULL,
  `result` VARCHAR(60) NOT NULL,
  `detail` VARCHAR(1000) NOT NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin;
```
- No FK (auditoría inmutable). Índice implícito en PK para orden temporal.

---

### `ip_attempts` (Control de fuerza bruta por IP)
```sql
CREATE TABLE `ip_attempts` (
  `ip` VARCHAR(60) PRIMARY KEY,
  `failures` INT NOT NULL DEFAULT 0,
  `until` DOUBLE NOT NULL DEFAULT 0
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin;
```

---

### `sessions` (Sesiones API - tabla de estado del servidor)
```sql
CREATE TABLE `sessions` (
  `digest` VARCHAR(128) PRIMARY KEY,
  `account` VARCHAR(60) NOT NULL,
  `expires` DOUBLE NOT NULL
---

## Triggers de Protección (Inmutabilidad Emitidos)

Generados por `protection_triggers()` en `maria_store.py`:

```sql
-- Presupuesto emitido: no UPDATE
CREATE TRIGGER `protect_budgets_update` BEFORE UPDATE ON `budgets`
FOR EACH ROW BEGIN IF OLD.`status` = 'Emitido' THEN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Documento emitido protegido'; END IF; END;

-- Presupuesto emitido: no DELETE
CREATE TRIGGER `protect_budgets_delete` BEFORE DELETE ON `budgets`
FOR EACH ROW BEGIN IF OLD.`status` = 'Emitido' THEN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Documento emitido protegido'; END IF; END;

-- Líneas de presupuesto emitido: no INSERT
CREATE TRIGGER `protect_lines_insert` BEFORE INSERT ON `budget_lines`
FOR EACH ROW BEGIN IF (SELECT `status` FROM `budgets` WHERE `id` = NEW.`budget_id`) = 'Emitido' THEN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Documento emitido protegido'; END IF; END;

-- Líneas de presupuesto emitido: no UPDATE
CREATE TRIGGER `protect_lines_update` BEFORE UPDATE ON `budget_lines`
FOR EACH ROW BEGIN IF (SELECT `status` FROM `budgets` WHERE `id` = OLD.`budget_id`) = 'Emitido' OR (SELECT `status` FROM `budgets` WHERE `id` = NEW.`budget_id`) = 'Emitido' THEN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Documento emitido protegido'; END IF; END;

-- Líneas de presupuesto emitido: no DELETE
CREATE TRIGGER `protect_lines_delete` BEFORE DELETE ON `budget_lines`
FOR EACH ROW BEGIN IF (SELECT `status` FROM `budgets` WHERE `id` = OLD.`budget_id`) = 'Emitido' THEN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Documento emitido protegido'; END IF; END;

-- PDF cliente: no UPDATE
CREATE TRIGGER `protect_pdf_update` BEFORE UPDATE ON `customer_documents`
FOR EACH ROW BEGIN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Documento emitido protegido'; END;

-- PDF cliente: no DELETE
CREATE TRIGGER `protect_pdf_delete` BEFORE DELETE ON `customer_documents`
FOR EACH ROW BEGIN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Documento emitido protegido'; END;

-- issued_totals: no UPDATE
CREATE TRIGGER `protect_frozen_update` BEFORE UPDATE ON `issued_totals`
FOR EACH ROW BEGIN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Documento emitido protegido'; END;

-- issued_totals: no DELETE
CREATE TRIGGER `protect_frozen_delete` BEFORE DELETE ON `issued_totals`
FOR EACH ROW BEGIN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Documento emitido protegido'; END;

-- issued_totals: no INSERT en presupuesto emitido
CREATE TRIGGER `protect_frozen_insert` BEFORE INSERT ON `issued_totals`
FOR EACH ROW BEGIN IF (SELECT `b`.`status` FROM `budget_lines` `l` JOIN `budgets` `b` ON `b`.`id` = `l`.`budget_id` WHERE `l`.`id` = NEW.`line_id`) = 'Emitido' THEN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Documento emitido protegido'; END IF; END;
```

---

## Migración desde SQLite (v6)

Ver `migrate_to_maria.py`:
1. Validar esquema origen (`validate_source_schema`) — rechaza columnas/tablas inesperadas.
2. Generar DDL MariaDB desde SQLite (`schema_from_sqlite`).
3. Crear BD destino `sefel_test_*` / `sefel_prod`.
4. Copiar datos tabla por tabla (orden: `budgets` primero por FKs).
5. Verificar `foreign_key_check` en destino.
6. Insertar `schema_version=6` en `sefel_metadata`.
7. Generar manifest JSON con conteos y checksums.

---

## Provisión Runtime (Usuario Limitado)

Ver `provision_maria.py`:
- Crea BD `sefel_runtime_*` con mismo esquema.
- Usuario MySQL dedicado solo con permisos `SELECT, INSERT, UPDATE, DELETE` (sin DDL).
- Credenciales guardadas en `runtime.json` (archivo privado, no en repo).

---

## Respaldo Programado

Ver `server_backup.py`:
- `MariaStore._export_snapshot()` → SQLite temporal → sanitiza (quita `users`, `sessions`, `audit`, `ip_attempts`) → comprime → SHA-256.
- Programar via cron/Task Scheduler en VPS.
- Retención: según política (ej. 30 días).

---

## Checks de Integridad (Nivel BD)

| Tabla | Check |
|-------|-------|
| `users` | `role IN ('Administrador','Cargo Mayor','Jefe de Terreno')` |
| `contacts` | `kind IN ('Cliente','Proveedor')`, `active IN (0,1)` |
| `resources` | `category IN (...)`, `price >= 0`, `active IN (0,1)` |
| `items` | `active IN (0,1)` |
| `apu_catalog` | `active IN (0,1)` |
| `apu_components` | `consumption > 0` |
| `item_apus` | `factor > 0` |
| `budgets` | `status IN ('En elaboración','Emitido')`, `date REGEXP` |
| `budget_lines` | `quantity > 0`, `unit_price >= 0` |
| `issued_totals` | `subtotal >= 0` |
| `projects` | `state IN (...)` |
| `project_allocations` | `amount >= 0` |
| `project_expenses` | `amount > 0`, `date REGEXP` |
| `project_commitments` | `amount > 0` |
| `ip_attempts` | `until` timestamp |
| `sessions` | `expires` timestamp |

---

## Índices Recomendados (Adicionales)

```sql
-- Para listados frecuentes
CREATE INDEX `idx_audit_at` ON `audit` (`at`);
CREATE INDEX `idx_audit_account` ON `audit` (`account`);
CREATE INDEX `idx_project_expenses_project_date` ON `project_expenses` (`project_id`, `date`);
CREATE INDEX `idx_project_commitments_project` ON `project_commitments` (`project_id`);
```

---

## Notas para Frontend (TypeScript)

- Mapear `BIGINT` → `number` (hasta 2^53 seguro) o `string` si se prefiere.
- `VARCHAR` monetarios → `Decimal` (usar `decimal.js`).
- `TEXT` fechas → `string` ISO 8601.
- `LONGTEXT` JSON → parsear con `JSON.parse()`.
- `LONGBLOB` PDF → `Uint8Array` / `Blob`.
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin;
```
- `digest` = SHA-256(token). Token nunca se almacena en claro.
- TTL: 1800s (30 min). Limpieza automática en login.

---

### `sefel_metadata` (Versionado de esquema)
```sql
CREATE TABLE `sefel_metadata` (
  `schema_version` INT PRIMARY KEY
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin;

INSERT INTO `sefel_metadata` VALUES (6);
```
- Verificado en `MariaStore.__init__`. Debe ser 6 (o 5 con `allow_legacy_export`).
  `id` BIGINT PRIMARY KEY AUTO_INCREMENT,
  `budget_id` BIGINT NOT NULL UNIQUE,
  `state` VARCHAR(60) NOT NULL CHECK (state IN ('Enviado a cliente','Proyecto Aprobado','Proyecto en Ejecución','Proyecto Finalizado')),
  `updated_at` VARCHAR(60) NOT NULL,
  FOREIGN KEY (`budget_id`) REFERENCES `budgets`(`id`) ON DELETE RESTRICT ON UPDATE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin;
```
- Código de obra derivado: `OBR-{id:06d}` (no almacenado, calculado en app).

---

### `project_allocations` (Presupuesto interno manual por categoría)
```sql
CREATE TABLE `project_allocations` (
  `project_id` BIGINT NOT NULL,
  `category` VARCHAR(60) NOT NULL CHECK (category IN ('Material','Mano de obra','Equipo','Herramienta')),
  `amount` VARCHAR(60) NOT NULL CHECK (CAST(`amount` AS DECIMAL(30,8)) >= 0),
  PRIMARY KEY (`project_id`, `category`),
  FOREIGN KEY (`project_id`) REFERENCES `projects`(`id`) ON DELETE RESTRICT ON UPDATE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin;
```
  `id` BIGINT PRIMARY KEY AUTO_INCREMENT,
  `code` VARCHAR(60) NOT NULL UNIQUE,
  `name` VARCHAR(180) NOT NULL,
  `category` VARCHAR(60) NOT NULL CHECK (category IN ('Material','Mano de obra','Equipo','Herramienta')),
  `unit` VARCHAR(60) NOT NULL,
  `price` VARCHAR(60) NOT NULL CHECK (CAST(`price` AS DECIMAL(30,8)) >= 0),
  `active` TINYINT(1) NOT NULL CHECK (active IN (0,1)),
  `supplier_id` BIGINT,
  FOREIGN KEY (`supplier_id`) REFERENCES `contacts`(`id`) ON DELETE RESTRICT ON UPDATE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin;

CREATE INDEX `idx_resources_category_active` ON `resources` (`category`, `active`);
CREATE INDEX `idx_resources_supplier` ON `resources` (`supplier_id`);
```
