"""Business downloads exclude credentials; offline disaster backups remain complete."""
import sqlite3


def sanitize_business_backup(path):
    db=sqlite3.connect(path)
    try:
        db.execute('PRAGMA secure_delete=ON')
        with db:
            for table in ('project_assignments', 'worker_enrollment', 'installation_owner', 'users'):
                if db.execute('SELECT 1 FROM sqlite_master WHERE type=? AND name=?', ('table', table)).fetchone():
                    db.execute('DELETE FROM '+table)
            db.execute('DELETE FROM audit')
        # Compact the download so deleted password hashes cannot survive in free pages.
        db.execute('VACUUM')
        if db.execute('PRAGMA integrity_check').fetchone()[0]!='ok' or db.execute('PRAGMA foreign_key_check').fetchall():
            raise ValueError('La exportación no supera la verificación de integridad.')
    finally:db.close()
