"""Verify private attachments in an offline SQLite snapshot."""

import hashlib
from contextlib import closing

from core import EXPENSE_RECEIPTS, PROJECT_DOCUMENTS
from receipts import MAX_RECEIPT_BYTES, RECEIPT_CHUNK_BYTES


class AttachmentSnapshotError(ValueError):
    """An incomplete or changed attachment makes the snapshot unsafe to import."""


def invalid_attachment_ids(source, scope):
    """Yield invalid attachment IDs without loading complete files into memory."""
    metadata = f'SELECT id,size_bytes,sha256 FROM {scope.table}'
    chunks = (
        f'SELECT part_number, CASE WHEN length(content) BETWEEN 1 AND ? THEN content END '
        f'FROM {scope.chunks_table} WHERE {scope.chunk_key}=? ORDER BY part_number'
    )
    for identifier, size, expected in source.execute(metadata):
        if type(size) is not int or not 1 <= size <= MAX_RECEIPT_BYTES:
            yield identifier
            continue
        digest = hashlib.sha256()
        length = 0
        with closing(source.execute(chunks, (RECEIPT_CHUNK_BYTES, identifier))) as pieces:
            for position, (part, data) in enumerate(pieces):
                if part != position or not isinstance(data, bytes):
                    break
                length += len(data)
                if length > size:
                    break
                digest.update(data)
            else:
                if length == size and digest.hexdigest() == expected:
                    continue
        yield identifier


def validate_attachment_records(source):
    for scope, noun in ((EXPENSE_RECEIPTS, 'comprobante'), (PROJECT_DOCUMENTS, 'documento de proyecto')):
        if next(invalid_attachment_ids(source, scope), None) is not None:
            raise AttachmentSnapshotError(f'El origen contiene un {noun} con integridad inválida.')
