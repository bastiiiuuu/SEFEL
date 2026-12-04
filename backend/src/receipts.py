"""Content and file name validation for private receipts."""

import io
import unicodedata
import warnings

from PIL import Image
from pypdf import PdfReader, apply_configuration
from pypdf.errors import PyPdfError
from pypdf.generic import ArrayObject, DictionaryObject, IndirectObject


MAX_RECEIPT_BYTES = 10_000_000
RECEIPT_CHUNK_BYTES = 256 * 1024
MAX_IMAGE_PIXELS = 40_000_000
MAX_PDF_OBJECTS = 20_000
FORMATS = {'JPEG': 'image/jpeg', 'PNG': 'image/png'}
EXTENSIONS = {'application/pdf': {'.pdf'}, 'image/jpeg': {'.jpg', '.jpeg'}, 'image/png': {'.png'}}
PDF_ACTIVE_KEYS = frozenset(('/A', '/AA', '/AcroForm', '/AF', '/EmbeddedFiles', '/EF', '/JS',
                             '/JavaScript', '/OpenAction', '/RichMediaContent', '/XFA'))
PDF_ACTIVE_SUBTYPES = frozenset(('/3D', '/FileAttachment', '/Movie', '/RichMedia', '/Screen', '/Sound'))


def _validate_pdf(content):
    try:
        if not content.rstrip().endswith(b'%%EOF'):
            raise ValueError('Marcador de fin ausente.')
        with apply_configuration(maximum_declared_stream_length=MAX_RECEIPT_BYTES,
                                 zlib_maximum_output_length=16_000_000,
                                 page_tree_maximum_page_entries=200):
            reader = PdfReader(io.BytesIO(content), strict=True, xref_stream_maximum_entries=MAX_PDF_OBJECTS)
            if reader.is_encrypted:
                raise ValueError('Documento cifrado.')
            pending, seen = [reader.root_object], set()
            count = 0
            while pending:
                node = pending.pop()
                count += 1
                if count > MAX_PDF_OBJECTS:
                    raise ValueError('Documento demasiado complejo.')
                if isinstance(node, IndirectObject):
                    ref = (node.idnum, node.generation)
                    if ref in seen:
                        continue
                    seen.add(ref)
                    node = node.get_object()
                if isinstance(node, DictionaryObject):
                    if (PDF_ACTIVE_KEYS.intersection(node) or node.get('/Type') == '/Action'
                            or str(node.get('/Subtype')) in PDF_ACTIVE_SUBTYPES):
                        raise ValueError('Contenido activo en el PDF.')
                    pending.extend(value for value in node.values()
                                   if isinstance(value, (IndirectObject, DictionaryObject, ArrayObject)))
                elif isinstance(node, ArrayObject):
                    pending.extend(value for value in node
                                   if isinstance(value, (IndirectObject, DictionaryObject, ArrayObject)))
            if not 1 <= len(reader.pages) <= 200:
                raise ValueError('Número de páginas inválido.')
    except (PyPdfError, OSError, ValueError, TypeError, RecursionError, KeyError) as error:
        raise ValueError('El comprobante PDF debe ser legible y no contener acciones, adjuntos ni cifrado.') from error


def _image_media_type(content):
    try:
        with warnings.catch_warnings():
            warnings.simplefilter('error', Image.DecompressionBombWarning)
            with Image.open(io.BytesIO(content), formats=list(FORMATS)) as image:
                if image.width * image.height > MAX_IMAGE_PIXELS or getattr(image, 'n_frames', 1) != 1:
                    raise ValueError('Dimensiones o cuadros inválidos.')
                media_type = FORMATS[image.format]
                image.verify()
            with Image.open(io.BytesIO(content), formats=list(FORMATS)) as image:
                image.load()
        return media_type
    except (OSError, ValueError, Image.DecompressionBombError, Image.DecompressionBombWarning) as error:
        raise ValueError('El comprobante debe ser una imagen JPEG, PNG o un PDF válido.') from error


def validate_receipt(filename, content):
    if not isinstance(content, bytes) or not 1 <= len(content) <= MAX_RECEIPT_BYTES:
        raise ValueError('El comprobante debe tener contenido y pesar como máximo 10 MB.')
    if not isinstance(filename, str):
        raise ValueError('Indica el nombre del archivo.')
    filename = unicodedata.normalize('NFC', filename.strip())
    if (not 1 <= len(filename) <= 150 or filename.startswith('.')
            or any(not char.isprintable() or char in '\\/:*?"<>|' for char in filename)):
        raise ValueError('Usa un nombre de archivo válido de hasta 150 caracteres.')

    if content.startswith(b'%PDF-'):
        _validate_pdf(content)
        media_type = 'application/pdf'
    else:
        media_type = _image_media_type(content)
    stem, dot, extension = filename.rpartition('.')
    if not stem or (dot + extension.lower()) not in EXTENSIONS[media_type]:
        raise ValueError('La extensión no corresponde al contenido del comprobante.')
    return filename, media_type
