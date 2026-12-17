-- Aplicar con respaldo y verificación previa. MariaDB ejecuta DDL con commit implícito.
SET @old_project_state_check = (
    SELECT tc.CONSTRAINT_NAME
    FROM information_schema.TABLE_CONSTRAINTS tc
    JOIN information_schema.CHECK_CONSTRAINTS cc
      ON cc.CONSTRAINT_SCHEMA=tc.CONSTRAINT_SCHEMA AND cc.CONSTRAINT_NAME=tc.CONSTRAINT_NAME
    WHERE tc.TABLE_SCHEMA=DATABASE() AND tc.TABLE_NAME='projects'
      AND tc.CONSTRAINT_TYPE='CHECK' AND LOWER(cc.CHECK_CLAUSE) LIKE '%state%'
    LIMIT 1
);
SET @drop_project_check = IF(@old_project_state_check IS NULL, 'SELECT 1',
    CONCAT('ALTER TABLE projects DROP CONSTRAINT `', REPLACE(@old_project_state_check, '`', '``'), '`'));
PREPARE project_migration_stmt FROM @drop_project_check;
EXECUTE project_migration_stmt;
DEALLOCATE PREPARE project_migration_stmt;
ALTER TABLE projects
    MODIFY COLUMN budget_id BIGINT NULL,
    ADD COLUMN IF NOT EXISTS project_name VARCHAR(1000) NOT NULL DEFAULT '',
    ADD COLUMN IF NOT EXISTS project_client VARCHAR(1000) NOT NULL DEFAULT '',
    ADD COLUMN IF NOT EXISTS project_client_id BIGINT NULL,
    ADD CONSTRAINT project_state_v17 CHECK (state IN ('Sin presupuesto','En elaboración',
        'Enviado a cliente','Proyecto Aprobado','Proyecto en Ejecución','Proyecto Finalizado'));
SET @project_client_fk_exists = (SELECT COUNT(*) FROM information_schema.REFERENTIAL_CONSTRAINTS
    WHERE CONSTRAINT_SCHEMA=DATABASE() AND TABLE_NAME='projects' AND CONSTRAINT_NAME='project_client_fk');
SET @add_project_client_fk = IF(@project_client_fk_exists > 0, 'SELECT 1',
    'ALTER TABLE projects ADD CONSTRAINT project_client_fk FOREIGN KEY (project_client_id) REFERENCES contacts(id) ON DELETE RESTRICT ON UPDATE RESTRICT');
PREPARE project_migration_stmt FROM @add_project_client_fk;
EXECUTE project_migration_stmt;
DEALLOCATE PREPARE project_migration_stmt;
