"""Datos ficticios identificados; carga incremental sin reemplazar registros."""
from datetime import date
from core import PROJECT_STATES

RESOURCES=[
 ('MAT01','Cemento 25 kg','Material','saco','4800'),('MAT02','Arena gruesa','Material','m³','28000'),
 ('MAT03','Gravilla','Material','m³','32000'),('MAT04','Hormigón premezclado','Material','m³','120000'),
 ('MAT05','Malla electrosoldada','Material','panel','29000'),('MAT06','Perfil acero','Material','kg','2000'),
 ('MAT07','Electrodos','Material','kg','4500'),('MAT08','Anticorrosivo','Material','gal','22000'),
 ('MAT09','Pintura interior','Material','gal','19000'),('MAT10','Pasta muro','Material','kg','1800'),
 ('MAT11','Cerámica','Material','m²','10500'),('MAT12','Adhesivo cerámico','Material','saco','8500'),
 ('MAT13','Fragüe','Material','kg','3800'),('MAT14','Luminaria LED','Material','un','25000'),
 ('MAT15','Cable 2,5 mm²','Material','m','900'),('MAT16','Tubo conduit','Material','m','1200'),
 ('MAT17','Pino dimensionado','Material','pieza','4500'),('MAT18','Tornillos','Material','caja','6500'),
 ('MAT19','Polietileno','Material','m²','1000'),('MAT20','Solera','Material','un','4200'),
 ('MO01','Soldador','Mano de obra','h','16000'),('MO02','Ayudante','Mano de obra','h','6500'),
 ('MO03','Maestro albañil','Mano de obra','h','11000'),('MO04','Pintor','Mano de obra','h','9000'),
 ('MO05','Electricista','Mano de obra','h','13000'),('MO06','Carpintero','Mano de obra','h','11000'),
 ('EQ01','Equipo soldadura','Equipo','h','16000'),('EQ02','Placa compactadora','Equipo','h','8500'),
 ('EQ03','Betonera','Equipo','h','6000'),('EQ04','Retroexcavadora','Equipo','h','42000'),
 ('EQ05','Camión tolva','Equipo','viaje','85000'),('EQ06','Andamio','Equipo','día','15000'),
 ('HE01','Rodillo y brocha','Herramienta','juego','7000'),('HE02','Esmeril angular','Herramienta','h','2500'),
 ('HE03','Taladro','Herramienta','h','3000'),('HE04','Herramientas albañilería','Herramienta','juego','18000')]

APUS=[
 ('ACERO','Estructura metálica','m²',[('MAT06','5'),('MO01','0.5'),('EQ01','0.25')]),
 ('PINTURA','Pintura interior dos manos','m²',[('MAT09','0.12'),('MAT10','0.15'),('MO04','0.25'),('HE01','0.02')]),
 ('RADIER','Radier hormigón 10 cm','m²',[('MAT04','0.1'),('MAT05','0.08'),('MAT19','1.1'),('MO03','0.3'),('MO02','0.3'),('EQ02','0.02')]),
 ('CERAMICA','Instalación de cerámica','m²',[('MAT11','1.08'),('MAT12','0.2'),('MAT13','0.2'),('MO03','0.6'),('HE04','0.01')]),
 ('LUZ','Instalación de luminaria LED','un',[('MAT14','1'),('MAT15','3'),('MAT16','2'),('MO05','0.75'),('HE03','0.1')]),
 ('MOLD','Moldaje de madera','m²',[('MAT17','1.5'),('MAT18','0.05'),('MO06','0.7'),('MO02','0.4'),('HE03','0.1')]),
 ('TIERRA','Excavación mecanizada','m³',[('EQ04','0.12'),('MO02','0.15'),('EQ05','0.07')]),
 ('SOLERA','Instalación de solera','m',[('MAT20','1'),('MAT02','0.03'),('MAT01','0.15'),('MO03','0.3'),('MO02','0.2')])]


def populate(store):
    store.guard()
    for n,name in enumerate(['Constructora Ejemplo DEMO','Comunidad Los Aromos DEMO','Taller Industrial DEMO','Oficinas Central DEMO'],1):
        code=f'DEMO-C{n:02}'
        if not any(c['code']==code for c in store.contacts('Cliente')):
            store.save_contact('Cliente',code,name,email=f'cliente{n}@example.test',address='Dirección ficticia de demostración')
    for n,name in enumerate(['Materiales de Obra DEMO','Arriendo Equipos DEMO','Servicios Técnicos DEMO'],1):
        code=f'DEMO-PR{n:02}'
        if not any(c['code']==code for c in store.contacts('Proveedor')):
            store.save_contact('Proveedor',code,name,email=f'proveedor{n}@example.test')
    suppliers={c['code']:c['id'] for c in store.contacts('Proveedor')}
    resources={r['code']:r['id'] for r in store.resources()}
    for code,name,category,unit,price in RESOURCES:
        full='DEMO-'+code
        if full not in resources:
            supplier=suppliers['DEMO-PR02' if category=='Equipo' else 'DEMO-PR03' if category=='Mano de obra' else 'DEMO-PR01']
            resources[full]=store.save_resource(full,name+' DEMO',category,unit,price,supplier_id=supplier)
    items={r['code']:r['id'] for r in store.items()}
    for code,name,unit,components in APUS:
        full='DEMO-P-'+code
        if full not in items:
            iid=store.save_item(full,name+' DEMO','Caso ficticio para evaluación. Revisar consumos y tarifas antes de un uso real.',unit)
            items[full]=iid
            for resource,quantity in components:store.set_component(iid,resources['DEMO-'+resource],quantity)
    clients=[c for c in store.contacts('Cliente') if c['code'].startswith('DEMO-C')]
    scenarios=[('001','Habilitación de oficina',[('PINTURA','85'),('CERAMICA','24'),('LUZ','8')],None),
      ('002','Estructura metálica',[('ACERO','40'),('PINTURA','65')],0),
      ('003','Patio y pavimento',[('RADIER','60'),('SOLERA','25'),('TIERRA','12')],1),
      ('004','Ampliación de taller',[('ACERO','28'),('MOLD','15'),('RADIER','35'),('LUZ','6')],2),
      ('005','Mantención de áreas comunes',[('PINTURA','120'),('SOLERA','12'),('LUZ','10')],3)]
    budgets={b['code'] for b in store.budgets()}
    for index,(code,name,lines,state) in enumerate(scenarios):
        full='DEMO-PRE-'+code
        if full in budgets:continue
        bid=store.save_budget(full,date.today().isoformat(),name+' DEMO',client_id=clients[index%len(clients)]['id'])
        for item,quantity in lines:store.add_line(bid,items['DEMO-P-'+item],quantity)
        if state is not None:
            from documents import build_pdf
            store.issue(bid);store.document_bytes(bid,build_pdf(store.customer_document(bid)));store.mark_sent(bid)
            pid=next(p['id'] for p in store.projects() if p['budget_id']==bid)
            for target in PROJECT_STATES[1:state+1]:store.advance_project(pid,target)
    return {'resources':len(store.resources()),'items':len(store.items()),'clients':len(store.contacts('Cliente')),
            'suppliers':len(store.contacts('Proveedor')),'budgets':len(store.budgets()),'projects':len(store.projects())}
