# Referencia histórica de API RC5

> Para integración vigente usa el [contrato compartido](../../API-CONTRACT.md).
No es un contrato inventado para SEFEL 2.0. Swagger público está deshabilitado por la implementación original.

GET /health: {"service":"SEFEL","version":"1.8.0-rc5"} en esta fuente; sin autenticación.
POST /v1/login: JSON {"name":"cuenta_local","password":"secreto_local"}; devuelve token, account, expires_in=1800. No conservar ni compartir tokens. El servidor guarda el digest SHA-256 y expiración en SQLite de sesiones.
POST /v1/logout: Authorization: Bearer <token>; devuelve {"closed":true}.
POST /v1/call: Authorization Bearer, JSON {"method":"resources","args":[],"kwargs":{}}. Límite cuerpo 65536 bytes; máximo 15 args y 15 kwargs. Solo se admiten métodos listados. Los permisos se comprueban en servidor con rol vigente.

wire.py codifica Decimal como {"$decimal":"22000.00"} y bytes como {"$bytes":"base64"}. Los campos persistidos como texto decimal mantienen su tipo. Cada respuesta RPC correcta incluye X-SEFEL-Revision. Para las escrituras, If-Match acepta la revisión global. En las ediciones de presupuesto también admite X-SEFEL-Budget-Revision leído de budget o lines para el mismo presupuesto. Conservar la revisión original junto a los datos del formulario. Véase [concurrencia](CONCURRENCY-REVIEW.md).

Errores: 401 sesión/credenciales, 403 permiso, 404 método no disponible, 409 conflicto/duplicado/documento protegido, 422 validación, 429 límite/bloqueo y 500 error interno sin detalles privados. No repetir automáticamente una escritura cuyo resultado sea incierto.

## Firmas de operaciones del dominio
Las firmas describen argumentos reales; validación, estados y reglas se conservan en los métodos y pruebas. Las extensiones académicas se instalan al importar core.

- `accounts(self)` — lectura/consulta
- `active_project_financials(self)` — lectura/consulta
- `add_commitment(self, pid, category, description, value)` — escritura
- `add_expense(self, pid, category, date, description, value, reference='', commitment_id=None)` — escritura
- `add_line(self, bid, iid, quantity)` — escritura
- `advance_project(self, pid, new_state)` — escritura
- `allowed(self, permission='business')` — lectura/consulta
- `apu_breakdown(self, aid)` — lectura/consulta
- `apu_cost(self, iid)` — lectura/consulta
- `apu_items(self, aid)` — lectura/consulta
- `apu_template_cost(self, aid)` — lectura/consulta
- `apus(self)` — lectura/consulta
- `block_account(self, name)` — escritura
- `breakdown(self, iid)` — lectura/consulta
- `budget(self, bid)` — lectura/consulta
- `budget_summaries(self)` — lectura/consulta
- `budgets(self)` — lectura/consulta
- `close_commitment(self, pid, cid, reason)` — escritura
- `commitments(self, pid)` — lectura/consulta
- `company(self)` — lectura/consulta
- `contacts(self, kind, search='')` — lectura/consulta
- `cost_summary(self, pid)` — lectura/consulta
- `create_account(self, name, password, role)` — escritura
- `customer_document(self, bid)` — lectura/consulta
- `document_bytes(self, bid, content=None)` — lectura/consulta
- `expenses(self, pid)` — lectura/consulta
- `issue(self, bid)` — escritura
- `item_apus(self, iid)` — lectura/consulta
- `items(self)` — lectura/consulta
- `lines(self, bid)` — lectura/consulta
- `link_apu(self, iid, aid, factor='1')` — escritura
- `mark_sent(self, bid)` — escritura
- `projects(self)` — lectura/consulta
- `remove_apu_component(self, aid, rid)` — escritura
- `remove_component(self, iid, rid)` — escritura
- `remove_line(self, bid, lid)` — escritura
- `resources(self, search='', category='Todas')` — lectura/consulta
- `role(self)` — lectura/consulta
- `save_apu(self, code, name, unit, active=True, aid=None)` — escritura
- `save_budget(self, code, date, project, client='', bid=None, client_id=None)` — escritura
- `save_company(self, name, tax_id='', email='', phone='', address='')` — escritura
- `save_contact(self, kind, code, name, tax_id='', email='', phone='', address='', active=True, cid=None)` — escritura
- `save_item(self, code, name, description, unit, active=True, iid=None, create_apu=True)` — escritura
- `save_resource(self, code, name, category, unit, price, active=True, rid=None, supplier_id=None)` — escritura
- `security_events(self)` — lectura/consulta
- `set_allocations(self, pid, values)` — escritura
- `set_apu_component(self, aid, rid, consumption)` — escritura
- `set_component(self, iid, rid, consumption)` — escritura
- `set_supplier(self, rid, cid)` — escritura
- `total(self, bid)` — lectura/consulta
- `unblock_account(self, name)` — escritura
- `unlink_apu(self, iid, aid)` — escritura
- `void_expense(self, pid, eid, reason)` — escritura

Operaciones especiales: backup, block_ip, ip_blocks, load_demo, revision, unblock_ip. Revisar ramas explícitas en api_server.py; no son acceso libre a cualquier método Python.

## Operaciones con efectos económicos y de catálogo

Los identificadores son enteros positivos. Las fechas usan YYYY-MM-DD. Las cantidades, precios y factores aceptan texto decimal canónico o el objeto $decimal. Precio de recurso y cantidad admiten hasta 4 decimales. El consumo y el factor admiten 6. Los importes finales se redondean a 2 decimales con HALF_UP. Los unitarios calculados y sus parciales conservan precisión. Cargo Mayor puede modificar el catálogo y realizar operaciones de negocio. Jefe de Terreno consulta el catálogo y ejecuta el flujo de presupuesto según su rol. Administrador técnico gestiona las operaciones de seguridad.

| Método y entrada | Resultado y validación principal | Revisión y efecto |
| --- | --- | --- |
| `save_budget(code,date,project,client='',bid=null,client_id=null)` | ID. Obra y fecha obligatorias. Cliente opcional en borrador. Si se pasa client_id debe ser cliente activo. | Global en alta. Global o presupuesto en edición. Transaccional. |
| `budget(bid)`, `lines(bid)`, `total(bid)` | Cabecera, líneas con cantidad/unitario/subtotal y total Decimal, respectivamente. Emitido usa valores guardados. | Las dos primeras lecturas retornan revisión por presupuesto. |
| `add_line(bid,iid,quantity)` | Incorpora la partida o sustituye la línea existente y su fotografía de catálogo. Debe estar activa, con APU y recursos aptos. | Global o presupuesto. Transacción, sin idempotencia de solicitud. |
| `remove_line(bid,lid)`, `issue(bid)` | Rechazan emitidos. Eliminar requiere que la línea pertenezca al borrador. Emitir exige cliente y líneas. | Global o presupuesto. Issue congela subtotales y datos del cliente en una transacción. |
| `document_bytes(bid)` | Bytes PDF. Presupuesto emitido. Comprueba el hash y genera el documento si falta. RPC rechaza adjuntar contenido. | Sin If-Match. Una repetición recupera el PDF canónico de existir. |
| `resources(search='',category='Todas')`, `items()`, `apus()` | Listas de catálogo sin paginación. | Lectura. |
| `save_resource`, `save_item`, `save_apu`, `save_contact` | ID. Requieren datos obligatorios, código único y reglas de negocio de la entidad. Alta con código nulo o vacío. En modo estricto la edición conserva el código actual. | Cargo Mayor. If-Match global, escritura transaccional. |
| `apu_breakdown(aid)`, `apu_template_cost(aid)`, `item_apus(iid)` | Componentes con parcial decimal en texto, costo Decimal, y asociaciones con factor, respectivamente. | Lectura. |
| `cost_summary(pid)`, `active_project_financials()` | Cifras por categoría y suma de aprobados o en ejecución, respectivamente. Gastos anulados y proyectos finalizados no cuentan en el agregado activo. | Lectura. Los saldos negativos se mantienen. La ausencia de gastos vigentes se indica por has_recorded_expenses. |

Con JSON `{"method":"add_line","args":[21,7,"2.5000"]}` se guarda la cubicación indicada en un borrador existente. Un 409 exige releer y conciliar la edición. Un 422 indica validación o estado incompatible. Si se pierde una respuesta, comprobar el estado antes de enviar otra escritura. La API actual no ofrece claves de idempotencia.
