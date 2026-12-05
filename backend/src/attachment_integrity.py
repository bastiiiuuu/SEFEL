"""Shared rules for persisted private attachments and their file names."""

import hashlib
import unicodedata
from contextlib import closing


MAX_RECEIPT_BYTES = 10_000_000
RECEIPT_CHUNK_BYTES = 256 * 1024
MAX_CHUNKS = (MAX_RECEIPT_BYTES + RECEIPT_CHUNK_BYTES - 1) // RECEIPT_CHUNK_BYTES
EXTENSIONS = {'application/pdf': {'.pdf'}, 'image/jpeg': {'.jpg', '.jpeg'}, 'image/png': {'.png'}}
SIGNATURES = {
    'application/pdf': b'%PDF-',
    'image/jpeg': bytes.fromhex('ff d8 ff'),
    'image/png': bytes.fromhex('89 50 4e 47 0d 0a 1a 0a'),
}


def attachment_file_name(filename):
    if not isinstance(filename, str):
        raise ValueError('Indica el nombre del archivo.')
    filename = unicodedata.normalize('NFC', filename.strip())
    if (not 1 <= len(filename) <= 150 or filename.startswith('.')
            or any(not char.isprintable() or char in '\\\\/:*?"<>|' for char in filename)):
        raise ValueError('Usa un nombre de archivo válido de hasta 150 caracteres.')
    return filename


def check_attachment_extension(filename, media_type):
    stem, dot, extension = filename.rpartition('.')
    if not stem or (dot + extension.lower()) not in EXTENSIONS.get(media_type, ()):
        raise ValueError('La extensión no corresponde al contenido del comprobante.')


def verify_stored_attachment(db, chunks_table, chunk_key, identifier, metadata, *, collect=False):
    """Verify bounded fragments from an internal attachment table, optionally returning bytes."""
    filename, media_type, size, expected = metadata
    message = 'El adjunto almacenado no supera la verificación de integridad.'
    if type(size) is not int or not 1 <= size <= MAX_RECEIPT_BYTES or not isinstance(media_type, str):
        raise ValueError(message)
    try:
        if attachment_file_name(filename) != filename:
            raise ValueError('Nombre de archivo sin normalizar.')
        check_attachment_extension(filename, media_type)
    except ValueError as error:
        raise ValueError(message) from error

    signature = SIGNATURES[media_type]
    query = (
        f'SELECT part_number, CASE WHEN length(content) BETWEEN 1 AND ? THEN content END AS data '
        f'FROM {chunks_table} WHERE {chunk_key}=? ORDER BY part_number LIMIT ?'
    )
    prefix = b''
    length = 0
    digest = hashlib.sha256()
    payload = bytearray() if collect else None
    with closing(db.execute(query, (RECEIPT_CHUNK_BYTES, identifier, MAX_CHUNKS + 1))) as pieces:
        for position, row in enumerate(pieces):
            part, data = (row['part_number'], row['data']) if isinstance(row, dict) else row
            if position >= MAX_CHUNKS or part != position or not isinstance(data, bytes):
                raise ValueError(message)
            length += len(data)
            if length > size:
                raise ValueError(message)
            if len(prefix) < len(signature):
                prefix += data[:len(signature) - len(prefix)]
            digest.update(data)
            if payload is not None:
                payload.extend(data)

    if prefix != signature or length != size or digest.hexdigest() != expected:
        raise ValueError(message)
    return bytes(payload) if payload is not None else None
