-- Ejecutar desde el cliente MariaDB sobre un esquema SEFEL 6 aislado y respaldado.
DELIMITER //
BEGIN NOT ATOMIC
    DECLARE old_count, exact_count INT;
    DECLARE old_name VARCHAR(64);

    IF (SELECT COUNT(*) FROM sefel_metadata WHERE schema_version=6) <> 1 THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='Se requiere un esquema SEFEL 6.';
    END IF;

    SELECT COUNT(*), MIN(CONSTRAINT_NAME) INTO old_count, old_name
    FROM information_schema.CHECK_CONSTRAINTS
    WHERE CONSTRAINT_SCHEMA=DATABASE() AND TABLE_NAME='budget_lines'
      AND REPLACE(REPLACE(LOWER(CHECK_CLAUSE), '`', ''), ' ', '') =
          'unit_priceregexp''^[0-9]+([.][0-9]+)?$''andcast(unit_priceasdecimal(30,8))>=0';

    SELECT COUNT(*) INTO exact_count
    FROM information_schema.CHECK_CONSTRAINTS
    WHERE CONSTRAINT_SCHEMA=DATABASE() AND TABLE_NAME='budget_lines'
      AND CONSTRAINT_NAME='chk_budget_lines_unit_price_exact'
      AND REPLACE(REPLACE(LOWER(CHECK_CLAUSE), '`', ''), ' ', '') =
          'unit_priceregexp''^[0-9]+([.][0-9]+)?$''';

    IF old_count=1 AND exact_count=0 THEN
        EXECUTE IMMEDIATE CONCAT(
            'ALTER TABLE `budget_lines` DROP CONSTRAINT `', REPLACE(old_name, '`', '``'), '`, ',
            'ADD CONSTRAINT `chk_budget_lines_unit_price_exact` CHECK (`unit_price` REGEXP ''^[0-9]+([.][0-9]+)?$'')'
        );
    ELSEIF old_count<>0 OR exact_count<>1 THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='La restricción de costo unitario no coincide con la versión esperada.';
    END IF;
END //
DELIMITER ;
