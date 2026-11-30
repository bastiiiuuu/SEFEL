"""Populate a fresh presentation fixture through the SEFEL business operations."""

import secrets
from pathlib import Path

from core import PROJECT_STATES, Store
from documents import build_pdf


def synthetic_rut(number):
    total = sum(int(digit) * (index % 6 + 2) for index, digit in enumerate(reversed(str(number))))
    digit = (11 - total % 11) % 11
    return f'{number}-{digit if digit != 10 else "K"}'


def populate_presentation(source):
    source = Path(source)
    if source.exists():
        raise ValueError('La base de preparación debe ser nueva.')
    profiles = [
        ('Administrador principal', 'Elena', 'Montes', None),
        ('Administrador', 'Gabriel', 'Silva', 'Administrador'),
        ('Cargo Mayor', 'Valentina', 'Rojas', 'Cargo Mayor'),
        ('Jefe de Terreno', 'Tomás', 'Vidal', 'Jefe de Terreno'),
    ]
    store = Store(source)
    try:
        store.automatic_creation_codes = True
        accounts = [
            dict(profile=profile, name=f'{first} {last}', rut=synthetic_rut(99000101 + index),
                 email=f'presentacion-{index + 1}@example.test', password=secrets.token_urlsafe(30))
            for index, (profile, first, last, _) in enumerate(profiles)
        ]
        owner = accounts[0]
        store.initialize_owner('propietario-presentacion', owner['password'],
                               rut_value=owner['rut'], full_name=owner['name'])
        for (_, first, last, _), account in zip(profiles[1:], accounts[1:]):
            store.submit_worker(account['rut'], None, first, last, account['email'], account['password'])
        store.submit_worker(synthetic_rut(99000105), None, 'Paula', 'Fuentes',
                            'solicitud@example.test', secrets.token_urlsafe(30))
        store.login(owner['rut'], owner['password'])
        pending = {row['rut']: row['id'] for row in store.worker_records()}
        for (_, _, _, role), account in zip(profiles[1:], accounts[1:]):
            store.review_worker(pending[account['rut']], 'approve', role)

        supplier = store.save_contact('Proveedor', None, 'Suministros Cordillera',
                                      email='ventas@suministros.example.test')
        client = store.save_contact('Cliente', None, 'Inmobiliaria Valle Norte',
                                    email='obras@vallenorte.example.test')
        concrete = store.save_resource(None, 'Hormigón premezclado G25', 'Material', 'm³',
                                       '112000', supplier_id=supplier)
        tile = store.save_resource(None, 'Cerámica esmaltada', 'Material', 'm²', '12500',
                                   supplier_id=supplier)
        mortar = store.save_resource(None, 'Adhesivo para cerámica', 'Material', 'kg', '540',
                                     supplier_id=supplier)
        worker = store.save_resource(None, 'Maestro de primera', 'Mano de obra', 'h', '10500')
        equipment = store.save_resource(None, 'Vibrador de hormigón', 'Equipo', 'h', '3200')
        tool = store.save_resource(None, 'Llana dentada', 'Herramienta', 'h', '900')
        radier = store.save_item(None, 'Radier G25 de 10 cm',
                                 'Colocación sobre base preparada. Precios referenciales en CLP.', 'm²')
        for rid, quantity in [(concrete, '0.105'), (worker, '0.32'), (equipment, '0.08')]:
            store.set_component(radier, rid, quantity)
        floor = store.save_item(None, 'Revestimiento cerámico de piso',
                                'Instalación sobre superficie nivelada. Precios referenciales en CLP.', 'm²')
        for rid, quantity in [(tile, '1.08'), (mortar, '5'), (worker, '0.7'), (tool, '0.7')]:
            store.set_component(floor, rid, quantity)
        bid = store.save_budget(None, '2026-11-30', 'Habilitación de centro comunitario', client_id=client)
        store.add_line(bid, radier, '120')
        store.add_line(bid, floor, '85')
        store.issue(bid)
        store.document_bytes(bid, build_pdf(store.customer_document(bid)))
        store.mark_sent(bid)
        project = store.projects()[0]['id']
        store.advance_project(project, PROJECT_STATES[1])
        commitment = store.add_commitment(project, 'Material', 'Suministro de pavimentos', '500000')
        store.add_expense(project, 'Material', '2026-11-30', 'Compra inicial de pavimentos',
                          '135000', commitment_id=commitment)
        draft = store.save_budget(None, '2026-11-30', 'Mejoramiento de acceso peatonal', client_id=client)
        store.add_line(draft, radier, '42.5')
        return accounts
    finally:
        store.close()
