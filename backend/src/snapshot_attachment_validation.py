"""Verify private attachments in an offline SQLite snapshot."""

from attachment_integrity import verify_stored_attachment
from core import EXPENSE_RECEIPTS, PROJECT_DOCUMENTS


class AttachmentSnapshotError(ValueError):
    """An incomplete or changed attachment makes the snapshot unsafe to import."""


def invalid_attachment_ids(source, scope):
    """Yield invalid attachment IDs without loading complete files into memory."""
    metadata = f'SELECT id,file_name,media_type,size_bytes,sha256 FROM {scope.table}'
    for identifier, *fields in source.execute(metadata):
        try:
            verify_stored_attachment(source, scope.chunks_table, scope.chunk_key, identifier, fields)
        except ValueError:
            yield identifier


def validate_attachment_records(source):
    for scope, noun in ((EXPENSE_RECEIPTS, 'comprobante'), (PROJECT_DOCUMENTS, 'documento de proyecto')):
        if next(invalid_attachment_ids(source, scope), None) is not None:
            raise AttachmentSnapshotError(f'El origen contiene un {noun} con integridad inválida.')
