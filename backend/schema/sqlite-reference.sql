CREATE INDEX budget_state_date ON budgets(status,date);
CREATE INDEX component_resource ON components(resource_id);
CREATE INDEX expense_project ON project_expenses(project_id);
CREATE INDEX resource_category ON resources(category,active);
CREATE TABLE apu_catalog(
      id INTEGER PRIMARY KEY, code TEXT NOT NULL UNIQUE, name TEXT NOT NULL,
      unit TEXT NOT NULL, active INTEGER NOT NULL CHECK(active IN (0,1)));
CREATE TABLE apu_components(
      apu_id INTEGER NOT NULL REFERENCES apu_catalog(id),
      resource_id INTEGER NOT NULL REFERENCES resources(id),
      consumption TEXT NOT NULL CHECK(CAST(consumption AS REAL)>0),
      PRIMARY KEY(apu_id,resource_id));
CREATE TABLE apus(
          id INTEGER PRIMARY KEY, item_id INTEGER NOT NULL UNIQUE REFERENCES items(id));
CREATE TABLE audit(
          id INTEGER PRIMARY KEY, at TEXT NOT NULL, account TEXT NOT NULL,
          device TEXT NOT NULL, origin TEXT NOT NULL, app TEXT NOT NULL,
          event TEXT NOT NULL, result TEXT NOT NULL, detail TEXT NOT NULL);
CREATE TABLE budget_lines(
          id INTEGER PRIMARY KEY, budget_id INTEGER NOT NULL REFERENCES budgets(id),
          item_id INTEGER NOT NULL REFERENCES items(id), code TEXT NOT NULL,
          name TEXT NOT NULL, unit TEXT NOT NULL, quantity TEXT NOT NULL,
          unit_price TEXT NOT NULL, breakdown TEXT NOT NULL,
          UNIQUE(budget_id,item_id));
CREATE TABLE budgets(
          id INTEGER PRIMARY KEY, code TEXT NOT NULL UNIQUE, date TEXT NOT NULL,
          project TEXT NOT NULL, client TEXT NOT NULL,
          status TEXT NOT NULL CHECK(status IN ('En elaboración','Emitido')),
          issued_at TEXT, client_id INTEGER REFERENCES contacts(id),
          client_snapshot TEXT NOT NULL DEFAULT '{}');
CREATE TABLE company(
          id INTEGER PRIMARY KEY CHECK(id=1), name TEXT NOT NULL,
          tax_id TEXT NOT NULL DEFAULT '',email TEXT NOT NULL DEFAULT '',
          phone TEXT NOT NULL DEFAULT '',address TEXT NOT NULL DEFAULT '');
CREATE TABLE components(
          apu_id INTEGER NOT NULL REFERENCES apus(id),
          resource_id INTEGER NOT NULL REFERENCES resources(id),
          consumption TEXT NOT NULL CHECK(CAST(consumption AS REAL)>0),
          PRIMARY KEY(apu_id,resource_id));
CREATE TABLE contacts(
                  id INTEGER PRIMARY KEY, kind TEXT NOT NULL CHECK(kind IN ('Cliente','Proveedor')),
                  code TEXT NOT NULL, name TEXT NOT NULL, tax_id TEXT NOT NULL DEFAULT '',
                  email TEXT NOT NULL DEFAULT '',phone TEXT NOT NULL DEFAULT '',address TEXT NOT NULL DEFAULT '',
                  active INTEGER NOT NULL CHECK(active IN (0,1)),UNIQUE(kind,code));
CREATE TABLE customer_documents(
                  budget_id INTEGER PRIMARY KEY REFERENCES budgets(id), content BLOB NOT NULL,
                  sha256 TEXT NOT NULL, created_at TEXT NOT NULL);
CREATE TABLE expense_commitments(
      expense_id INTEGER PRIMARY KEY REFERENCES project_expenses(id),
      commitment_id INTEGER NOT NULL REFERENCES project_commitments(id));
CREATE TABLE issued_totals(
      line_id INTEGER PRIMARY KEY REFERENCES budget_lines(id), subtotal TEXT NOT NULL);
CREATE TABLE item_apus(
      item_id INTEGER NOT NULL REFERENCES items(id),
      apu_id INTEGER NOT NULL REFERENCES apu_catalog(id),
      factor TEXT NOT NULL CHECK(CAST(factor AS REAL)>0), PRIMARY KEY(item_id,apu_id));
CREATE TABLE items(
          id INTEGER PRIMARY KEY, code TEXT NOT NULL UNIQUE, name TEXT NOT NULL,
          description TEXT NOT NULL, unit TEXT NOT NULL,
          active INTEGER NOT NULL CHECK(active IN (0,1)));
CREATE TABLE project_allocations(
                  project_id INTEGER NOT NULL REFERENCES projects(id),
                  category TEXT NOT NULL CHECK(category IN ('Material','Mano de obra','Equipo','Herramienta')),
                  amount TEXT NOT NULL CHECK(CAST(amount AS REAL)>=0),
                  PRIMARY KEY(project_id,category));
CREATE TABLE project_commitments(
      id INTEGER PRIMARY KEY, project_id INTEGER NOT NULL REFERENCES projects(id),
      category TEXT NOT NULL CHECK(category IN ('Material','Mano de obra','Equipo','Herramienta')),
      description TEXT NOT NULL, amount TEXT NOT NULL CHECK(CAST(amount AS REAL)>0),
      account TEXT NOT NULL, created_at TEXT NOT NULL, closed_reason TEXT, closed_at TEXT);
CREATE TABLE project_expenses(
                  id INTEGER PRIMARY KEY, project_id INTEGER NOT NULL REFERENCES projects(id),
                  category TEXT NOT NULL CHECK(category IN ('Material','Mano de obra','Equipo','Herramienta')),
                  date TEXT NOT NULL, description TEXT NOT NULL, reference TEXT NOT NULL,
                  amount TEXT NOT NULL CHECK(CAST(amount AS REAL)>0),
                  account TEXT NOT NULL, created_at TEXT NOT NULL,
                  void_reason TEXT, voided_at TEXT);
CREATE TABLE projects(
                  id INTEGER PRIMARY KEY, budget_id INTEGER NOT NULL UNIQUE REFERENCES budgets(id),
                  state TEXT NOT NULL CHECK(state IN ('Enviado a cliente','Proyecto Aprobado','Proyecto en Ejecución','Proyecto Finalizado')),
                  updated_at TEXT NOT NULL);
CREATE TABLE resources(
          id INTEGER PRIMARY KEY, code TEXT NOT NULL UNIQUE, name TEXT NOT NULL,
          category TEXT NOT NULL CHECK(category IN ('Material','Mano de obra','Equipo','Herramienta')),
          unit TEXT NOT NULL, price TEXT NOT NULL CHECK(CAST(price AS REAL)>=0),
          active INTEGER NOT NULL CHECK(active IN (0,1)),
          supplier_id INTEGER REFERENCES contacts(id),
          tax_treatment TEXT CHECK(tax_treatment IN ('creditable_included','full_cost')),
          cost_category TEXT CHECK(cost_category IN ('Mano de obra','Ingeniería')));
CREATE TABLE users(
          name TEXT PRIMARY KEY, salt BLOB NOT NULL, digest BLOB NOT NULL,
          iterations INTEGER NOT NULL, failures INTEGER NOT NULL DEFAULT 0,
          locked_until REAL NOT NULL DEFAULT 0, role TEXT NOT NULL DEFAULT 'Cargo Mayor' CHECK(role IN ('Administrador','Cargo Mayor','Jefe de Terreno')));
CREATE TRIGGER frozen_totals_delete BEFORE DELETE ON issued_totals BEGIN SELECT RAISE(ABORT,'Total emitido inmutable'); END;
CREATE TRIGGER frozen_totals_insert BEFORE INSERT ON issued_totals WHEN (SELECT b.status FROM budget_lines l JOIN budgets b ON b.id=l.budget_id WHERE l.id=NEW.line_id)='Emitido' BEGIN SELECT RAISE(ABORT,'Total emitido inmutable'); END;
CREATE TRIGGER frozen_totals_update BEFORE UPDATE ON issued_totals BEGIN SELECT RAISE(ABORT,'Total emitido inmutable'); END;
CREATE TRIGGER immutable_budget BEFORE UPDATE ON budgets
          WHEN OLD.status='Emitido' BEGIN SELECT RAISE(ABORT,'Presupuesto emitido inmutable'); END;
CREATE TRIGGER immutable_lines_delete BEFORE DELETE ON budget_lines
          WHEN (SELECT status FROM budgets WHERE id=OLD.budget_id)='Emitido'
          BEGIN SELECT RAISE(ABORT,'Presupuesto emitido inmutable'); END;
CREATE TRIGGER immutable_lines_insert BEFORE INSERT ON budget_lines
          WHEN (SELECT status FROM budgets WHERE id=NEW.budget_id)='Emitido'
          BEGIN SELECT RAISE(ABORT,'Presupuesto emitido inmutable'); END;
CREATE TRIGGER immutable_lines_update BEFORE UPDATE ON budget_lines
          WHEN (SELECT status FROM budgets WHERE id=OLD.budget_id)='Emitido'
            OR (SELECT status FROM budgets WHERE id=NEW.budget_id)='Emitido'
          BEGIN SELECT RAISE(ABORT,'Presupuesto emitido inmutable'); END;
CREATE TRIGGER keep_budget BEFORE DELETE ON budgets
          WHEN OLD.status='Emitido' BEGIN SELECT RAISE(ABORT,'Presupuesto emitido inmutable'); END;
CREATE TRIGGER keep_customer_pdf_delete BEFORE DELETE ON customer_documents
                  BEGIN SELECT RAISE(ABORT,'Documento emitido inmutable'); END;
CREATE TRIGGER keep_customer_pdf_update BEFORE UPDATE ON customer_documents
                  BEGIN SELECT RAISE(ABORT,'Documento emitido inmutable'); END;
