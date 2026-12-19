"""Diseño de cotización aprobado; no calcula importes ni altera documentos emitidos."""
import io
import sys
from decimal import Decimal
from pathlib import Path
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.platypus import Image, KeepTogether, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from core import money
from budget_sale_pricing import percentage_of_direct


def build_pdf(data):
    out = io.BytesIO()
    doc = SimpleDocTemplate(out, pagesize=A4, leftMargin=13*mm, rightMargin=13*mm,
                            topMargin=10*mm, bottomMargin=12*mm, title='Cotización ' + data['code'])
    regular = ParagraphStyle('Quote', fontName='Helvetica', fontSize=8.5, leading=12)
    bold = ParagraphStyle('QuoteBold', parent=regular, fontName='Helvetica-Bold')
    centered = ParagraphStyle('QuoteTitle', parent=bold, fontSize=18, leading=22, alignment=TA_CENTER)
    right = ParagraphStyle('QuoteRight', parent=regular, fontSize=7.5, alignment=TA_RIGHT, splitLongWords=1)
    bold_right = ParagraphStyle('QuoteBoldRight', parent=bold, alignment=TA_RIGHT, splitLongWords=1)
    signature = ParagraphStyle('QuoteSignature', parent=bold, alignment=TA_CENTER)
    def p(value, style=regular):
        return Paragraph(escape(str(value)).replace('\n', '<br/>'), style)
    def amount(value):
        return money(value)
    def numeric(value, width, style=right):
        # Keep every digit on one line, including fractional resource costs.
        size = min(style.fontSize, style.fontSize * max(width - 5*mm, 1) / max(stringWidth(value, style.fontName, style.fontSize), 1))
        return p(value, ParagraphStyle('QuoteNumber', parent=style, fontSize=size, leading=max(size + 2, 6)))
    def qty(value):
        return format(Decimal(value), ',f').translate(str.maketrans(',.', '.,'))
    def unit_price(value):
        integer, _, fraction = format(Decimal(value), ',f').partition('.')
        return f"$ {integer.replace(',', '.')},{fraction.rstrip('0').ljust(2, '0')}"

    w = 184*mm
    logo = Path(getattr(sys, '_MEIPASS', Path(__file__).resolve().parent)) / 'assets' / 'logo.png'
    meta = [p(f"N.º cotización: {data['code']}", bold), p(f"Fecha: {data['date']}", bold)]
    if validity := data.get('validity'):
        meta.append(p(f"COTIZACIÓN VÁLIDA POR {validity['days']} DÍAS", bold))
        if validity.get('valid_from') and validity.get('valid_until'):
            meta.append(p(f"Vigencia del {validity['valid_from']} al {validity['valid_until']}"))
    header = Table([[Image(str(logo), width=26*mm, height=26*mm), p('COTIZACIÓN', centered), meta]],
                   colWidths=[37*mm, 70*mm, 77*mm])
    header.setStyle(TableStyle([('VALIGN',(0,0),(-1,-1),'TOP'), ('TOPPADDING',(0,0),(-1,-1),0),
                                ('LEFTPADDING',(0,0),(-1,-1),0), ('RIGHTPADDING',(0,0),(-1,-1),0)]))
    company = data.get('company') or {}
    def details(name, contact):
        result = [p(f'Nombre: {name}')]
        for label, key in [('Dirección','address'),('RUT','tax_id'),('Teléfono','phone'),('Correo','email')]:
            result.append(p(f'{label}: {contact.get(key) or "—"}'))
        return result
    contacts = Table([[p('Datos Empresa', bold), p('Datos Cliente', bold)],
                      [details(company.get('name') or 'SEFEL LTDA', company), details(data['client'], data)]],
                     colWidths=[w/2,w/2])
    contacts.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),colors.HexColor('#e5e5e5')),
                                  ('VALIGN',(0,0),(-1,-1),'TOP'), ('TOPPADDING',(0,1),(-1,1),7),
                                  ('BOTTOMPADDING',(0,0),(-1,0),4)]))
    widths = [11*mm, 84*mm, 15*mm, 18*mm, 27*mm, 29*mm]
    rows = [[p('Ítem',bold),p('Descripción',bold),p('Unid.',bold),p('Cantidad',bold_right),p('Valor unit.',bold_right),p('Valor total',bold_right)],
            ['',p(data['project'],bold),'','','','']]
    for i, line in enumerate(data['lines'],1):
        rows.append([p(i),p(line['name']),p(line['unit']),numeric(qty(line['quantity']),widths[3]),
                     numeric(unit_price(line['unit_price']),widths[4]),numeric(amount(line['subtotal']),widths[5])])
    items = Table(rows, colWidths=widths, repeatRows=1, hAlign='LEFT')
    items.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),colors.HexColor('#e5e5e5')),
                               ('VALIGN',(0,0),(-1,-1),'TOP'), ('TOPPADDING',(0,1),(-1,-1),5),
                               ('BOTTOMPADDING',(0,1),(-1,-1),5), ('SPAN',(1,1),(-1,1)),
                               ('LEFTPADDING',(0,0),(-1,-1),2),('RIGHTPADDING',(0,0),(-1,-1),2)]))
    pricing = data.get('sale_pricing')
    summary_rows = []
    if pricing is not None:
        for label,key in [('COSTO DIRECTO','direct_cost'),('GG','overhead'),('UTILIDAD','profit'),('NETO','net'),('IVA 19 %','vat'),('TOTAL','gross_total')]:
            percent = percentage_of_direct(pricing[key], pricing['direct_cost']) if key in ('overhead', 'profit') else None
            percent_text = '' if percent is None else f"{format(percent, 'f').rstrip('0').rstrip('.').replace('.', ',')} %"
            summary_rows.append([p(label,bold),numeric(percent_text,18*mm,right),numeric(amount(pricing[key]),29*mm,bold_right)])
    else:
        summary_rows.append([p('TOTAL PRESUPUESTO',bold),'',numeric(amount(data['total']),29*mm,bold_right)])
    summary = Table(summary_rows, colWidths=[39*mm,18*mm,29*mm], hAlign='RIGHT')
    summary.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,-1),colors.HexColor('#e5e5e5')),
                                 ('VALIGN',(0,0),(-1,-1),'TOP'),('TOPPADDING',(0,0),(-1,-1),3),
                                 ('BOTTOMPADDING',(0,0),(-1,-1),3)]))
    considerations = Table([[p('Consideraciones:',bold)]], colWidths=[w], rowHeights=[25*mm])
    considerations.setStyle(TableStyle([('BOX',(0,0),(-1,-1),0.7,colors.black),('VALIGN',(0,0),(-1,-1),'TOP')]))
    signatures = Table([[p('Firma de la Empresa',signature),p('Firma del Cliente',signature)]], colWidths=[w/2,w/2], rowHeights=[25*mm])
    signatures.setStyle(TableStyle([('GRID',(0,0),(-1,-1),0.7,colors.black),('VALIGN',(0,0),(-1,-1),'BOTTOM'),('ALIGN',(0,0),(-1,-1),'CENTER')]))
    story = [header, Spacer(1,8*mm), contacts, Spacer(1,9*mm), items, Spacer(1,9*mm),
             KeepTogether([summary, Spacer(1,8*mm), considerations, Spacer(1,14*mm), signatures])]
    def footer(canvas, document):
        canvas.setFont('Helvetica',7)
        canvas.drawRightString(197*mm, 6*mm, f'Página {document.page}')
    doc.build(story, onFirstPage=footer, onLaterPages=footer)
    return out.getvalue()
