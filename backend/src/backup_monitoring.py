"""Select a published SEFEL snapshot from bounded file metadata reads."""
import re
import stat
from pathlib import Path


def has_completion_marker(path, snapshot):
    try:
        marker = path.with_suffix('.sha256')
        marker_info = marker.stat()
        if not stat.S_ISREG(marker_info.st_mode) or marker_info.st_mtime_ns < snapshot.st_mtime_ns:
            return False
        with marker.open('rb') as file:
            if not re.fullmatch(rb'[0-9a-fA-F]{64}(?:\r?\n)?', file.read(67)):
                return False
        with path.open('rb') as file:
            if path.suffix == '.sqlite3':
                return file.read(16) == b'SQLite format 3\x00'
            # A marker means publication completed; it does not prove restoration
            # or that the digest still matches the contents.
            header = file.read(4096)
            return b'-- MariaDB dump ' in header and snapshot.st_size > 0
    except OSError:
        # A concurrent publication, retention pass or unreadable file must not fail monitoring.
        return False


def backup_metric(directory):
    unavailable = {'status': 'unavailable', 'reason': 'Directorio de respaldos no configurado o inaccesible para el proceso API.'}
    if not directory:
        return unavailable

    candidates = []
    try:
        for path in Path(directory).iterdir():
            is_sqlite = path.name.startswith('SEFEL-') and path.suffix == '.sqlite3'
            is_native = path.name.startswith('SEFEL-native-') and path.suffix == '.sql'
            if not (is_sqlite or is_native):
                continue
            try:
                snapshot = path.stat()
            except OSError:
                continue
            if stat.S_ISREG(snapshot.st_mode):
                candidates.append((path, snapshot))
    except OSError:
        return unavailable

    candidates.sort(key=lambda item: (item[1].st_mtime_ns, item[0].name), reverse=True)
    for path, snapshot in candidates:
        if has_completion_marker(path, snapshot):
            return {'status': 'available', 'latest_file': path.name, 'size_bytes': snapshot.st_size,
                    'sha256_present': True, 'modified_epoch': int(snapshot.st_mtime)}
    return {'status': 'unavailable', 'reason': 'No hay respaldos con una marca SHA-256 completa en el directorio configurado.'}
