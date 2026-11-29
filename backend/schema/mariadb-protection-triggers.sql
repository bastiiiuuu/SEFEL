DELIMITER //
CREATE TRIGGER protect_budgets_update BEFORE UPDATE ON budgets FOR EACH ROW BEGIN IF OLD.status='Emitido' THEN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='Documento emitido protegido'; END IF; END//
CREATE TRIGGER protect_budgets_delete BEFORE DELETE ON budgets FOR EACH ROW BEGIN IF OLD.status='Emitido' THEN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='Documento emitido protegido'; END IF; END//
CREATE TRIGGER protect_lines_insert BEFORE INSERT ON budget_lines FOR EACH ROW BEGIN IF (SELECT status FROM budgets WHERE id=NEW.budget_id)='Emitido' THEN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='Documento emitido protegido'; END IF; END//
CREATE TRIGGER protect_lines_update BEFORE UPDATE ON budget_lines FOR EACH ROW BEGIN IF (SELECT status FROM budgets WHERE id=OLD.budget_id)='Emitido' OR (SELECT status FROM budgets WHERE id=NEW.budget_id)='Emitido' THEN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='Documento emitido protegido'; END IF; END//
CREATE TRIGGER protect_lines_delete BEFORE DELETE ON budget_lines FOR EACH ROW BEGIN IF (SELECT status FROM budgets WHERE id=OLD.budget_id)='Emitido' THEN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='Documento emitido protegido'; END IF; END//
CREATE TRIGGER protect_pdf_update BEFORE UPDATE ON customer_documents FOR EACH ROW BEGIN IF TRUE THEN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='Documento emitido protegido'; END IF; END//
CREATE TRIGGER protect_pdf_delete BEFORE DELETE ON customer_documents FOR EACH ROW BEGIN IF TRUE THEN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='Documento emitido protegido'; END IF; END//
CREATE TRIGGER protect_frozen_update BEFORE UPDATE ON issued_totals FOR EACH ROW BEGIN IF TRUE THEN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='Documento emitido protegido'; END IF; END//
CREATE TRIGGER protect_frozen_delete BEFORE DELETE ON issued_totals FOR EACH ROW BEGIN IF TRUE THEN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='Documento emitido protegido'; END IF; END//
CREATE TRIGGER protect_frozen_insert BEFORE INSERT ON issued_totals FOR EACH ROW BEGIN IF (SELECT b.status FROM budget_lines l JOIN budgets b ON b.id=l.budget_id WHERE l.id=NEW.line_id)='Emitido' THEN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='Documento emitido protegido'; END IF; END//
DELIMITER ;
