"""Read catalogue templates and validate resource rows without writing records."""

import csv
import io
from decimal import Decimal
from xml.etree.ElementTree import ParseError
from zipfile import BadZipFile, ZipFile

from defusedxml.ElementTree import fromstring
from defusedxml.common import DefusedXmlException
from openpyxl import Workbook, load_workbook
from openpyxl.utils.cell import column_index_from_string, coordinate_from_string
from openpyxl.utils.exceptions import CellCoordinatesException, InvalidFileException
from openpyxl.xml.constants import SHEET_MAIN_NS

from business_rules import catalog_unit_key, decimal_text
from core import CATEGORIES, amount, required


HEADERS = ('nombre', 'categoría', 'unidad', 'precio')
MAX_BYTES = 1_048_576
MAX_ROWS = 500


def resource_template(file_format):
    return import_template(file_format, HEADERS, 'Recursos')


def import_template(file_format, headers, sheet_title):
    if file_format == 'csv':
        buffer = io.StringIO(newline='')
        csv.writer(buffer, delimiter=';').writerow(headers)
        return buffer.getvalue().encode('utf-8-sig')
    if file_format == 'xlsx':
        buffer = io.BytesIO()
        workbook = Workbook()
        workbook.active.title = sheet_title
        workbook.active.append(headers)
        workbook.save(buffer)
        return buffer.getvalue()
    raise ValueError('Usa una plantilla CSV o Excel XLSX.')


def resource_identity(name, category, unit, price):
    return name.strip().casefold(), category.strip().casefold(), catalog_unit_key(unit), Decimal(price)


def template_decimal(value, *, positive=False, scale=4):
    if isinstance(value, float):
        # Excel cells can arrive as floats whose shortest representation uses an exponent.
        value = decimal_text(Decimal(str(value)))
    return decimal_text(amount(value, positive=positive, scale=scale).normalize())


def _headers_match(values, headers):
    return len(values) == len(headers) and all(
        isinstance(value, str) and value.strip().casefold() == header
        for value, header in zip(values, headers)
    )


def _csv_rows(content, headers):
    try:
        source = content.decode('utf-8-sig')
        for delimiter in (';', ','):
            reader = csv.reader(io.StringIO(source, newline=''), delimiter=delimiter, strict=True)
            try:
                header = next(reader, [])
            except csv.Error:
                continue
            if not _headers_match(header, headers):
                continue
            while True:
                row_number = reader.line_num + 1
                try:
                    row = next(reader, None)
                except csv.Error:
                    yield row_number, [], 'La fila tiene una estructura CSV inválida. Revisa sus comillas y separadores.'
                    return
                if row is None:
                    return
                yield row_number, row, None
        raise ValueError('Los encabezados CSV no corresponden a la plantilla seleccionada.')
    except UnicodeError as error:
        raise ValueError('El CSV debe usar codificación UTF-8.') from error


def _check_sheet_bounds(root, width):
    namespace = {'sheet': SHEET_MAIN_NS}
    row_number = 0
    for row in root.findall('sheet:sheetData/sheet:row', namespace):
        next_row = int(row.get('r', row_number + 1))
        if not row_number < next_row <= MAX_ROWS + 1:
            raise ValueError('El Excel supera las filas de la plantilla.')
        row_number = next_row
        column = 0
        for cell in row.findall('sheet:c', namespace):
            next_column = column + 1
            if coordinate := cell.get('r'):
                name, cell_row = coordinate_from_string(coordinate)
                next_column = column_index_from_string(name)
                if cell_row != row_number:
                    raise ValueError('El Excel contiene una referencia de celda inválida.')
            if not column < next_column <= width:
                raise ValueError('El Excel supera las columnas de la plantilla.')
            column = next_column


def _excel_rows(content, headers):
    try:
        with ZipFile(io.BytesIO(content)) as archive:
            members = archive.infolist()
            names = {member.filename for member in members}
            if (len(members) != len(names) or len(members) > 128
                    or sum(member.file_size for member in members) > 4 * MAX_BYTES):
                raise ValueError('El Excel supera los límites de la plantilla.')
            for name in names:
                if name.lower().endswith(('.xml', '.rels')):
                    root = fromstring(archive.read(name), forbid_dtd=True)
                    if root.tag == f'{{{SHEET_MAIN_NS}}}worksheet':
                        _check_sheet_bounds(root, len(headers))

        workbook = load_workbook(io.BytesIO(content), read_only=True, data_only=False, keep_links=False)
        try:
            if len(workbook.worksheets) != 1 or len(workbook.sheetnames) != 1:
                raise ValueError('El Excel debe contener una sola hoja de datos.')
            sheet = workbook.worksheets[0]
            sheet.reset_dimensions()
            rows = sheet.iter_rows(max_col=len(headers))
            if not _headers_match([cell.value for cell in next(rows, ())], headers):
                raise ValueError('Los encabezados Excel no corresponden a la plantilla seleccionada.')
            for row_number, row in enumerate(rows, start=2):
                error = None
                if any(cell.data_type in ('f', 'e') for cell in row):
                    error = 'Ingresa valores en lugar de fórmulas o errores de Excel.'
                yield row_number, [cell.value for cell in row], error
        finally:
            workbook.close()
    except (BadZipFile, CellCoordinatesException, DefusedXmlException, InvalidFileException,
            KeyError, ParseError, RuntimeError) as error:
        raise ValueError('El archivo Excel no tiene una estructura XLSX válida.') from error


def read_template_rows(content, file_format, headers):
    if not isinstance(content, bytes) or not 1 <= len(content) <= MAX_BYTES:
        raise ValueError('El archivo debe tener contenido y pesar como máximo 1 MiB.')
    readers = {'csv': _csv_rows, 'xlsx': _excel_rows}
    if not isinstance(file_format, str) or file_format not in readers:
        raise ValueError('Usa una plantilla CSV o Excel XLSX.')
    for index, (row_number, values, error) in enumerate(readers[file_format](content, headers), start=1):
        if index > MAX_ROWS:
            raise ValueError(f'La plantilla admite hasta {MAX_ROWS} filas de datos.')
        if error is None:
            if all(value is None or value == '' for value in values):
                continue
            if len(values) != len(headers):
                error = f'La fila debe tener las {len(headers)} columnas de la plantilla.'
        yield row_number, values, error


def read_resource_rows(content, file_format):
    rows = []
    errors = []
    first_rows = {}
    categories = {category.casefold(): category for category in CATEGORIES}
    for row_number, values, error in read_template_rows(content, file_format, HEADERS):
        try:
            if error:
                raise ValueError(error)
            name, category, unit, price = values
            category = categories.get(required(category, 'Categoría').casefold())
            if category is None:
                raise ValueError('Categoría inválida.')
            resource = {
                'row': row_number,
                'name': required(name, 'Nombre'),
                'category': category,
                'unit': required(unit, 'Unidad', 20),
                'price': template_decimal(price),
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
