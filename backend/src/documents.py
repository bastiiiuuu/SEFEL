"""Documento del cliente: no incluye composición ni consumos de APU."""
import io
import os
import re
import sys
import tempfile
from decimal import Decimal
from pathlib import Path
from xml.sax.saxutils import escape
from reportlab.lib import colors
from reportlab.lib.enums import TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, Image
from core import money


def quantity_text(value):
    return format(Decimal(value), ',f').translate(str.maketrans(',.', '.,'))


def unit_price_text(value):
    integer, _, fraction = format(Decimal(value), ',f').partition('.')
    return f"$ {integer.replace(',', '.')},{fraction.rstrip('0').ljust(2, '0')}"


def build_pdf(data):
    from quotation_layout import build_pdf as render_quote
    return render_quote(data)


def customer_pdf(store,bid,path):
    path=Path(path)
    if path.suffix.lower()!='.pdf':raise ValueError('El documento debe guardarse con extensión .pdf.')
    content=store.document_bytes(bid)
    if content is None:content=store.document_bytes(bid,build_pdf(store.customer_document(bid)))
    temporary=None
    try:
        with tempfile.NamedTemporaryFile(dir=path.parent,prefix='.sefel-',suffix='.tmp',delete=False) as f:
            temporary=Path(f.name);f.write(content);f.flush();os.fsync(f.fileno())
        os.replace(temporary,path)
    finally:
        if temporary is not None:temporary.unlink(missing_ok=True)
    return path
