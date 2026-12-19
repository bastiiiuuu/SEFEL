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
    output=io.BytesIO()
    doc=SimpleDocTemplate(output,pagesize=A4,leftMargin=20*mm,rightMargin=20*mm,topMargin=18*mm,bottomMargin=22*mm,
        title='Presupuesto '+data['code'],author='SEFEL Ingeniería y Construcción')
    styles=getSampleStyleSheet()
    styles.add(ParagraphStyle(name='MetaSEFEL',fontName='Helvetica',fontSize=9,leading=13,textColor=colors.HexColor('#555555')))
    styles.add(ParagraphStyle(name='TitleSEFEL',fontName='Helvetica-Bold',fontSize=21,leading=26,textColor=colors.HexColor('#171717')))
    styles.add(ParagraphStyle(name='RightSEFEL',parent=styles['Normal'],alignment=TA_RIGHT,fontSize=10,leading=14))
    styles.add(ParagraphStyle(name='CellSEFEL',parent=styles['Normal'],fontSize=9,leading=13))
    def p(text,style='CellSEFEL'):return Paragraph(escape(str(text)).replace('\n','<br/>'),styles[style])
    def numeric(text, width):
        style = styles['RightSEFEL']
        available = width - 13
        measured = stringWidth(text, style.fontName, style.fontSize)
        size = min(style.fontSize, max(8, style.fontSize * available / measured))
        # Wrap very wide amounts at thousands separators. Keep the fractional
        # part attached to its last group and preserve every digit.
        lines = ['']
        for group in re.split(r'(?<=\.)', text):
            candidate = lines[-1] + group
            if lines[-1] and stringWidth(candidate, style.fontName, size) > available:
                lines.append(group)
            else:
                lines[-1] = candidate
        return Paragraph('<br/>'.join(map(escape, lines)), ParagraphStyle('Number', parent=style, fontSize=size))

    # Account for the six-point padding on each side of the ReportLab frame.
    widths = [value * mm for value in (25, 34, 15, 19, 38, 34)]
    logo=Path(getattr(sys,'_MEIPASS',Path(__file__).resolve().parent))/'assets'/'logo.png'
    heading = [p('COTIZACIÓN', 'TitleSEFEL'),
               p(f"N.º {data['code']}   ·   Fecha: {data['date']}", 'MetaSEFEL')]
    if validity := data.get('validity'):
        heading.append(p(f"Vigencia del {validity['valid_from']} al {validity['valid_until']}", 'MetaSEFEL'))
    header = Table([[Image(str(logo), width=27*mm, height=27*mm), heading]],
                   colWidths=[42*mm, 123*mm], hAlign='LEFT')
    header.setStyle(TableStyle([
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('LINEBELOW', (0, 0), (-1, -1), 1.5, colors.HexColor('#c62828')),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 10),
    ]))

    company = data.get('company', {'name': 'SEFEL Ingeniería & Construcción'})

    def contact_details(title, name, contact):
        details = [p(title, 'MetaSEFEL'), p(name)]
        for label, key in [('Dirección', 'address'), ('RUT', 'tax_id'),
                           ('Teléfono', 'phone'), ('Correo', 'email')]:
            if contact.get(key):
                details.append(p(f'{label}: {contact[key]}'))
        return details

    contacts = Table([[
        contact_details('DATOS EMPRESA', company['name'], company),
        contact_details('DATOS CLIENTE', data['client'], data),
    ]], colWidths=[82.5*mm, 82.5*mm], hAlign='LEFT')
    contacts.setStyle(TableStyle([
        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ('BACKGROUND', (0, 0), (-1, -1), colors.HexColor('#f5f5f5')),
        ('TOPPADDING', (0, 0), (-1, -1), 8),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 8),
        ('LINEBEFORE', (1, 0), (1, 0), 0.5, colors.HexColor('#dddddd')),
    ]))
    story = [header, Spacer(1, 6*mm), contacts, Spacer(1, 4*mm),
             p('TRABAJO / PROYECTO', 'MetaSEFEL'), p(data['project']), Spacer(1, 7*mm)]
    headers = ['Ítem', 'Descripción', 'Unid.', 'Cantidad', 'Valor unit.', 'Valor total']
    rows=[[p(h) for h in headers]]
    for line in data['lines']:
        rows.append([p(line['code']), p(line['name']), p(line['unit']),
                     numeric(quantity_text(line['quantity']), widths[3]),
                     numeric(unit_price_text(line['unit_price']), widths[4]),
                     numeric(money(line['subtotal']), widths[5])])
    pricing = data.get('sale_pricing')
    summary_spans = []
    if pricing is not None:
        for label, key in (('Costo directo', 'direct_cost'), ('Gastos generales', 'overhead'),
                           ('Utilidad', 'profit'), ('Neto', 'net'), ('IVA 19 %', 'vat')):
            summary_spans.append(('SPAN', (0, len(rows)), (4, len(rows))))
            rows.append([p(label), '', '', '', '', numeric(money(pricing[key]), widths[5])])
        total_label = 'TOTAL CON IVA'
        total = pricing['gross_total']
        considerations = 'Consideraciones: valores en pesos chilenos. El total incluye IVA.'
    else:
        total_label = 'TOTAL PRESUPUESTO'
        total = data['total']
        considerations = 'Valores en pesos chilenos. Impuestos no incluidos.'
    rows.append([p(total_label), '', numeric(money(total), sum(widths[2:])), '', '', ''])
    rows.append([p(considerations + '\nPresupuesto emitido. Cualquier modificación requiere un nuevo documento.', 'MetaSEFEL'), '', '', '', '', ''])
    signatures = Table([[p('Firma de la Empresa', 'MetaSEFEL'), '', p('Firma del Cliente', 'MetaSEFEL')]],
                       colWidths=[60*mm, 15*mm, 60*mm], hAlign='CENTER')
    signatures.setStyle(TableStyle([
        ('LINEABOVE', (0, 0), (0, 0), 0.6, colors.HexColor('#777777')),
        ('LINEABOVE', (2, 0), (2, 0), 0.6, colors.HexColor('#777777')),
        ('LEFTPADDING', (0, 0), (-1, -1), 0),
    ]))
    rows.append([[Spacer(1, 9*mm), signatures], '', '', '', '', ''])
    table=Table(rows,colWidths=widths,repeatRows=1,hAlign='LEFT')
    table.setStyle(TableStyle([
        *summary_spans,
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#eeeeee')),
        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ('TOPPADDING', (0, 0), (-1, -1), 7),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 7),
        ('SPAN', (0, -3), (1, -3)),
        ('SPAN', (2, -3), (5, -3)),
        ('SPAN', (0, -2), (-1, -2)),
        ('SPAN', (0, -1), (-1, -1)),
        ('NOSPLIT', (0, -4), (-1, -1)),
        ('LINEABOVE', (0, -3), (-1, -3), 1, colors.HexColor('#c62828')),
        ('LINEBELOW', (0, 0), (-1, -3), 0.35, colors.HexColor('#dddddd')),
    ]))
    story.append(table)
    def footer(canvas,document):
        canvas.setStrokeColor(colors.HexColor('#dddddd'));canvas.line(20*mm,17*mm,190*mm,17*mm)
        canvas.setFont('Helvetica',8);canvas.setFillColor(colors.HexColor('#636363'))
        canvas.drawString(20*mm,12*mm,'SEFEL · Presupuesto comercial · No es un documento tributario')
        canvas.drawRightString(190*mm,12*mm,f'Página {document.page}')
    doc.build(story,onFirstPage=footer,onLaterPages=footer)
    return output.getvalue()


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
