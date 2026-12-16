"""Actualiza proyectos SQLite conservando identificadores y referencias."""
import sqlite3


def _has_project_draft_columns(db):
    return any(column[1] == 'project_name' for column in db.execute('PRAGMA table_info(projects)'))


def upgrade_project_drafts(db):
    if not isinstance(db, sqlite3.Connection):
        raise TypeError('Migración SQLite únicamente')
    if _has_project_draft_columns(db):
        return
    db.commit()
    db.execute('PRAGMA foreign_keys=OFF')
    try:
        db.execute('BEGIN IMMEDIATE')
        # Another connection may have upgraded the table while we waited for the write lock.
        if _has_project_draft_columns(db):
            db.commit()
            return
        db.execute("""CREATE TABLE projects_new (
            id INTEGER PRIMARY KEY, budget_id INTEGER UNIQUE REFERENCES budgets(id),
            state TEXT NOT NULL CHECK(state IN ('Sin presupuesto','En elaboración','Enviado a cliente',
                'Proyecto Aprobado','Proyecto en Ejecución','Proyecto Finalizado')),
            updated_at TEXT NOT NULL, project_name TEXT NOT NULL DEFAULT '',
            project_client TEXT NOT NULL DEFAULT '', project_client_id INTEGER REFERENCES contacts(id))""")
        db.execute("INSERT INTO projects_new(id,budget_id,state,updated_at) SELECT id,budget_id,state,updated_at FROM projects")
        db.execute('DROP TABLE projects')
        db.execute('ALTER TABLE projects_new RENAME TO projects')
        if db.execute('PRAGMA foreign_key_check').fetchone():
            raise ValueError('La migración de proyectos no conserva las referencias.')
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.execute('PRAGMA foreign_keys=ON')
