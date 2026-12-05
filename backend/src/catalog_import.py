"""Validate and resolve the links of Partida and APU templates before insertion."""

import hashlib
import json
from collections import defaultdict
from decimal import Decimal

from business_rules import catalog_unit_key
from core import required
from resource_import import import_template, read_template_rows, template_decimal
from wire import encode


HEADERS = {
    'apu': ('referencia', 'nombre', 'unidad', 'código recurso', 'consumo'),
    'partidas': ('referencia', 'nombre', 'descripción', 'unidad', 'código apu', 'factor'),
}


def _headers(catalog):
    if not isinstance(catalog, str) or catalog not in HEADERS:
        raise ValueError('Selecciona una plantilla de APU o Partidas.')
    return HEADERS[catalog]


def catalog_template(catalog, file_format):
    return import_template(file_format, _headers(catalog), 'APU' if catalog == 'apu' else 'Partidas')


def _metadata_key(row):
    return row['name'].strip().casefold(), catalog_unit_key(row['unit']), row['description'].strip().casefold()


def _existing_fingerprints(store, catalog):
    if catalog == 'apu':
        query = "SELECT a.id,a.name,a.unit,'' AS description,c.resource_id AS target_id,c.consumption AS quantity " \
                'FROM apu_catalog a LEFT JOIN apu_components c ON c.apu_id=a.id'
    else:
        query = 'SELECT i.id,i.name,i.unit,i.description,a.apu_id AS target_id,a.factor AS quantity ' \
                'FROM items i LEFT JOIN item_apus a ON a.item_id=i.id'
    metadata = {}
    links = defaultdict(set)
    for row in store.rows(query):
        identifier = row['id']
        metadata[identifier] = _metadata_key(row)
        if row['target_id'] is not None:
            links[identifier].add((row['target_id'], Decimal(row['quantity'])))
    return {(key, frozenset(links[identifier])) for identifier, key in metadata.items()}


def _decode_row(catalog, values):
    if catalog == 'apu':
        reference, name, unit, code, quantity = values
        description = ''
    else:
        reference, name, description, unit, code, quantity = values
        description = required(description, 'Descripción', 500)
    return (
        {'reference': required(reference, 'Referencia interna', 60), 'name': required(name, 'Nombre'),
         'description': description, 'unit': required(unit, 'Unidad', 20)},
        required(code, 'Código relacionado', 60),
        template_decimal(quantity, positive=True, scale=6),
    )


def _catalog_dependencies(store, catalog, groups):
    target_ids = sorted({link['target_id'] for group in groups for link in group['links']})
    if not target_ids:
        return []

    markers = ','.join('?' for _ in target_ids)
    if catalog == 'apu':
        return store.rows(f'SELECT id,category,price FROM resources WHERE id IN ({markers}) ORDER BY id', target_ids)
    return store.rows(f"""
        SELECT c.apu_id,c.resource_id,c.consumption,r.code,r.name,r.category,r.unit,r.price,r.active
        FROM apu_components c JOIN resources r ON r.id=c.resource_id
        WHERE c.apu_id IN ({markers})
        ORDER BY c.apu_id,c.resource_id
    """, target_ids)


def import_plan(store, catalog, content, file_format):
    headers = _headers(catalog)
    targets = defaultdict(list)
    lookup = 'SELECT id,code,name,unit,active FROM resources' if catalog == 'apu' else (
        'SELECT id,code,name,unit,active FROM apu_catalog'
    )
    for row in store.rows(lookup):
        targets[row['code'].casefold()].append(row)

    groups = {}
    seen_links = defaultdict(dict)
    errors = []
    for number, values, error in read_template_rows(content, file_format, headers):
        try:
            if error:
                raise ValueError(error)
            group, code, quantity = _decode_row(catalog, values)
            candidates = targets.get(code.casefold(), ())
            if len(candidates) != 1 or not candidates[0]['active']:
                raise ValueError('El código relacionado debe identificar un registro activo sin ambigüedad.')
            target = candidates[0]
            if catalog == 'partidas' and catalog_unit_key(target['unit']) != catalog_unit_key(group['unit']):
                raise ValueError('La unidad del APU debe coincidir con la unidad de la partida.')
            key = group['reference'].casefold()
            planned = groups.setdefault(key, {**group, 'row': number, 'links': []})
            if _metadata_key(planned) != _metadata_key(group):
                raise ValueError(f'La referencia tiene datos distintos de los indicados en la fila {planned["row"]}.')
            previous = seen_links[key].setdefault(target['id'], number)
            if previous != number:
                raise ValueError(f'La relación repite el registro de la fila {previous}.')
            planned['links'].append({'row': number, 'target_id': target['id'], 'code': target['code'],
                                     'name': target['name'], 'unit': target['unit'], 'quantity': quantity})
        except ValueError as problem:
            errors.append({'row': number, 'message': str(problem)})
    if not groups and not errors:
        raise ValueError('La plantilla debe incluir al menos un registro.')

    existing = _existing_fingerprints(store, catalog)
    seen_groups = {}
    planned = list(groups.values())
    for group in planned:
        key = (_metadata_key(group), frozenset((link['target_id'], Decimal(link['quantity'])) for link in group['links']))
        previous = seen_groups.setdefault(key, group['row'])
        if key in existing:
            errors.append({'row': group['row'], 'message': 'Ya existe un registro con esos datos y relaciones.'})
        elif previous != group['row']:
            errors.append({'row': group['row'], 'message': f'El registro repite los datos y relaciones de la fila {previous}.'})

    # Bind confirmation to resolved links and their current prices and components.
    digest = hashlib.sha256(catalog.encode('ascii') + b'\0' + file_format.encode('ascii') + b'\0')
    digest.update(hashlib.sha256(content).digest())
    dependencies = _catalog_dependencies(store, catalog, planned)
    digest.update(json.dumps(encode((planned, dependencies)), sort_keys=True, ensure_ascii=False).encode('utf-8'))
    return {'groups': planned, 'errors': sorted(errors, key=lambda row: row['row']), 'sha256': digest.hexdigest()}
