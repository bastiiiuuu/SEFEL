"""Verify and stage the exact bytes of a published logical backup."""

import hashlib
import re
import tempfile
from contextlib import contextmanager
from pathlib import Path


class SnapshotChecksumError(ValueError):
    """The published checksum cannot verify the SQLite file."""


@contextmanager
def verified_snapshot(path):
    path = Path(path)
    marker = path.with_suffix('.sha256')
    if marker == path:
        yield path
        return
    try:
        with marker.open('rb') as stream:
            expected = stream.read(67)
    except FileNotFoundError:
        if marker.is_symlink():
            raise SnapshotChecksumError('El archivo SHA-256 del respaldo no está disponible.') from None
        yield path
        return
    if not re.fullmatch(rb'[0-9a-fA-F]{64}(?:\r?\n)?', expected):
        raise SnapshotChecksumError('El archivo SHA-256 del respaldo tiene un formato inválido.')

    # Open SQLite on the verified bytes alone, independent of the source path and its WAL.
    with tempfile.TemporaryDirectory(prefix='.sefel-verify-', dir=path.parent) as directory:
        verified = Path(directory) / 'snapshot.sqlite3'
        digest = hashlib.sha256()
        with path.open('rb') as source, verified.open('xb') as target:
            while block := source.read(1024 * 1024):
                digest.update(block)
                target.write(block)
        if digest.hexdigest() != expected.strip().decode('ascii').lower():
            raise SnapshotChecksumError('El respaldo no coincide con la huella SHA-256 publicada.')
        yield verified
