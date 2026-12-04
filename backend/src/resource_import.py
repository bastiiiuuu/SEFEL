"""Read a resource template and validate its rows without changing the catalog."""

import csv
import io
from decimal import Decimal
from xml.etree.ElementTree import ParseError
from zipfile import BadZipFile, ZipFile

from defusedxml.ElementTree import fromstring
from defusedxml.common import DefusedXmlException
from openpyxl import Workbook, load_workbook
from openpyxl.utils.exceptions import InvalidFileException

from business_rules import decimal_text
from core import CATEGORIES, amount, required


HEADERS = ('nombre', 'categoría', 'unidad', 'precio')
MAX_BYTES = 1_048_576
MAX_ROWS = 500


def resource_template(file_format):
    if file_format == 'csv':
        buffer = io.StringIO(newline='')
        csv.writer(buffer, delimiter=';').writerow(HEADERS)
        return buffer.getvalue().encode('utf-8-sig')
    if file_format == 'xlsx':
        buffer = io.BytesIO()
        workbook = Workbook()
        workbook.active.title = 'Recursos'
        workbook.active.append(HEADERS)
        workbook.save(buffer)
        return buffer.getvalue()
    raise ValueError('Usa una plantilla CSV o Excel XLSX.')


def resource_identity(name, category, unit, price):
    return name.strip().casefold(), category.strip().casefold(), unit.strip().casefold(), Decimal(price)


def _headers_match(values):
    return len(values) == len(HEADERS) and all(
        isinstance(value, str) and value.strip().casefold() == header
        for value, header in zip(values, HEADERS)
    )


def _csv_rows(content):
    try:
        source = content.decode('utf-8-sig')
        for delimiter in (';', ','):
            reader = csv.reader(io.StringIO(source, newline=''), delimiter=delimiter, strict=True)
            try:
                header = next(reader, [])
            except csv.Error:
                continue
            if not _headers_match(header):
                continue
            while True:
                row_number = reader.line_num + 1
                row = next(reader, None)
                if row is None:
                    return
                yield row_number, row, None
        raise ValueError('Los encabezados CSV no corresponden a la plantilla de recursos.')
    except UnicodeError as error:
        raise ValueError('El CSV debe usar codificación UTF-8.') from error
    except csv.Error as error:
        raise ValueError('El CSV tiene una estructura inválida.') from error


def _excel_rows(content):
    try:
        with ZipFile(io.BytesIO(content)) as archive:
            members = archive.infolist()
            names = {member.filename for member in members}
            if (len(members) != len(names) or len(members) > 128
                    or sum(member.file_size for member in members) > 4 * MAX_BYTES):
                raise ValueError('El Excel supera los límites de la plantilla.')
            for name in names:
                if name.lower().endswith(('.xml', '.rels')):
                    fromstring(archive.read(name), forbid_dtd=True)

        workbook = load_workbook(io.BytesIO(content), data_only=False, keep_links=False)
        try:
            if len(workbook.worksheets) != 1 or len(workbook.sheetnames) != 1:
                raise ValueError('El Excel debe contener una sola hoja de recursos.')
            sheet = workbook.worksheets[0]
            if sheet.max_row > MAX_ROWS + 1 or sheet.max_column != len(HEADERS):
                raise ValueError('El Excel supera las filas o columnas de la plantilla.')
            rows = sheet.iter_rows()
            if not _headers_match([cell.value for cell in next(rows)]):
                raise ValueError('Los encabezados Excel no corresponden a la plantilla de recursos.')
            for row_number, row in enumerate(rows, start=2):
                error = None
                if any(cell.data_type in ('f', 'e') for cell in row):
                    error = 'Ingresa valores en lugar de fórmulas o errores de Excel.'
                yield row_number, [cell.value for cell in row], error
        finally:
            workbook.close()
    except (BadZipFile, DefusedXmlException, InvalidFileException, KeyError, ParseError, RuntimeError) as error:
        raise ValueError('El archivo Excel no tiene una estructura XLSX válida.') from error


def read_resource_rows(content, file_format):
    if not content or len(content) > MAX_BYTES:
        raise ValueError('El archivo debe tener contenido y pesar como máximo 1 MiB.')
    readers = {'csv': _csv_rows, 'xlsx': _excel_rows}
    if file_format not in readers:
        raise ValueError('Usa una plantilla CSV o Excel XLSX.')
    rows = []
    errors = []
    first_rows = {}
    categories = {category.casefold(): category for category in CATEGORIES}
    for index, (row_number, values, error) in enumerate(readers[file_format](content), start=1):
        if index > MAX_ROWS:
            raise ValueError(f'La plantilla admite hasta {MAX_ROWS} filas de datos.')
        if all(value is None or value == '' for value in values):
            continue
        try:
            if error:
                raise ValueError(error)
            if len(values) != len(HEADERS):
                raise ValueError('La fila debe tener cuatro columnas.')
            name, category, unit, price = values
            category = categories.get(required(category, 'Categoría').casefold())
            if category is None:
                raise ValueError('Categoría inválida.')
            resource = {
                'row': row_number,
                'name': required(name, 'Nombre'),
                'category': category,
                'unit': required(unit, 'Unidad', 20),
                'price': decimal_text(amount(price).normalize()),
            }
            key = resource_identity(resource['name'], resource['category'], resource['unit'], resource['price'])
            previous = first_rows.setdefault(key, row_number)
            if previous != row_number:
                raise ValueError(f'Recurso duplicado de la fila {previous}.')
            rows.append(resource)
        except ValueError as error:
            errors.append({'row': row_number, 'message': str(error)})
    if not rows and not errors:
        raise ValueError('La plantilla debe incluir al menos un recurso.')
    return {'rows': rows, 'errors': errors}
