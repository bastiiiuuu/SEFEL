"""Business downloads exclude credentials and financial replay state."""
import sqlite3


def sanitize_business_backup(path):
    db=sqlite3.connect(path)
    try:
        db.execute('PRAGMA secure_delete=ON')
        with db:
            db.execute('BEGIN IMMEDIATE')
            if db.execute("SELECT 1 FROM pragma_table_info('project_log_entries') WHERE name='author_account'").fetchone():
                trigger = db.execute(
                    "SELECT sql FROM sqlite_master WHERE type='trigger' AND name='keep_project_log_update'"
                ).fetchone()
                db.execute('DROP TRIGGER IF EXISTS keep_project_log_update')
                db.execute('UPDATE project_log_entries SET author_account=NULL WHERE author_account IS NOT NULL')
                if trigger is not None:
                    db.execute(trigger[0])
            if db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='project_progress_entries'").fetchone():
                trigger = db.execute("SELECT sql FROM sqlite_master WHERE type='trigger' AND name='keep_project_progress_update'").fetchone()
                db.execute('DROP TRIGGER IF EXISTS keep_project_progress_update')
                db.execute('UPDATE project_progress_entries SET account=NULL WHERE account IS NOT NULL')
                if trigger is not None:
                    db.execute(trigger[0])
            for table in ('financial_idempotency', 'project_assignments', 'worker_enrollment',
                          'installation_owner', 'users'):
                if db.execute('SELECT 1 FROM sqlite_master WHERE type=? AND name=?', ('table', table)).fetchone():
                    db.execute('DELETE FROM '+table)
            db.execute('DELETE FROM audit')
        # Compact the download so removed credentials and request keys cannot survive in free pages.
        db.execute('VACUUM')
        if db.execute('PRAGMA integrity_check').fetchone()[0]!='ok' or db.execute('PRAGMA foreign_key_check').fetchall():
            raise ValueError('La exportación no supera la verificación de integridad.')
    finally:db.close()
