# API-CONTRACT.md — Contrato real de la API SEFEL v1

## Búsqueda de recursos

`resources(search, category)` acepta la categoría vacía que envía el cliente al buscar por texto en todas las categorías. Equivale a `Todas`. Una categoría específica mantiene el filtro.

## Precio comercial y cotización

Con partidas en el borrador, `set_budget_sale_pricing` exige clasificar todos los recursos. Si falta una base tributaria devuelve 422 y conserva importes y revisión. Consultar `budget_tax_components`, completar la clasificación y recargar la revisión antes de volver a guardar. Los borradores vacíos admiten importes iniciales.

El administrador principal puede corregir el estado de proyecto al paso inmediatamente anterior con `advance_project(pid, new_state, reason)`. El historial conserva el motivo completo de 3 a 500 caracteres tras recortar espacios exteriores.

Windows y Android usan el mismo `POST /v1/call` con `Authorization: Bearer <token>`. Consultar `client_capabilities()` antes de habilitar funciones nuevas. Este bloque declara `budget-sale-pricing-v1`, `project-budget-items-v1` y `sodimac-manual-v1`.

| Método | `args` | Resultado y permiso |
| --- | --- | --- |
| `budget_sale_pricing` | `[bid]` | Desglose del borrador o fotografía de la emisión. Perfiles comerciales. Devuelve `null` para una emisión anterior a la migración 018. |
| `set_budget_sale_pricing` | `[bid, gross_total, overhead]` | Guarda el total con IVA y los gastos generales del borrador. Exige perfil comercial e `If-Match` con `X-SEFEL-Budget-Revision` de la lectura. |
| `document_bytes` | `[bid]` | PDF emitido, con bytes inmutables. En emisiones nuevas, desglose de venta con IVA, emisor SEFEL LTDA. y `sefel.ltda@gmail.com`. |

Ejemplo sintético de escritura: `{"method":"set_budget_sale_pricing","args":[17,"300000.01","12000.00"]}`. Enviar importes en CLP como cadenas con punto y hasta dos decimales. `gross_total: null` restablece el precio automático a costo directo más gastos generales, con IVA. `gross_override` devuelve la cadena normalizada o `null`. El resto de los campos (`direct_cost`, `overhead`, `profit`, `net`, `vat`, `gross_total`, `vat_rate`) son cadenas decimales. Para total manual, `net = redondear(gross_total / 1.19, 2)`, `vat = gross_total - net` y `profit = net - direct_cost - overhead`. La utilidad puede ser negativa. Editar partidas conserva el total manual y recalcula la utilidad. La emisión congela el desglose y la revisión de un emitido copia los ajustes a su nuevo borrador. [Tasa general de IVA según el SII](https://www.sii.cl/preguntas_frecuentes/impuestos_mensuales/001_130_0572.htm).

`total` y `customer_document.total` conservan el costo directo D-01. El precio final figura en `budget_sale_pricing.gross_total` y, cuando existe, en `customer_document.sale_pricing.gross_total`. El cliente conserva la revisión junto con el formulario y recarga `budget`, `lines`, `total` y `budget_sale_pricing` tras escribir o recibir `409`. Las cuatro lecturas deben coincidir en `X-SEFEL-Budget-Revision`. `403` indica falta de permiso y `422` indica argumentos o estado del presupuesto no válidos.

## Contrato operativo para Android

Usar la misma base y el mismo HTTPS de Windows. `POST /v1/login` emite el token y comunica expiración por inactividad y absoluta. `POST /v1/logout` revoca la sesión. Ante `401`, solicitar autenticación. Ante `429`, respetar `Retry-After` si está presente. El servidor bloquea la cuenta al tercer fallo y el perfil autorizado puede consultar `failures` y `locked_until` en `accounts`. La respuesta pública evita distinguir cuentas inexistentes, bloqueadas o con clave errónea.

- `projects()` limita Terreno a sus asignaciones vigentes. `project_budget_links(pid)` enumera adicionales. `project_budget_items(pid,bid)` entrega cabecera y partidas (`line_id`, `code`, `name`, `unit`, `quantity`) de un presupuesto emitido asociado a esa obra, base o adicional. Responde `403` si falta la asignación o el presupuesto emitido pertenece a otra obra. El detalle comercial y el PDF conservan sus permisos.
- `project_progress`, `project_progress_history`, `add_project_progress`, `project_log`, `add_project_log_entry`, `expenses`, `add_expense` y `resources` usan los contratos vigentes. El avance se mide sobre las partidas de la base. Terreno registra avances, bitácora, gastos y adjuntos en sus obras autorizadas y consulta catálogo según su perfil.
- Adjuntos: `GET/POST /v1/projects/{pid}/documents` y `GET/POST /v1/projects/{pid}/expenses/{expense_id}/receipts`. La carga envía bytes, `X-SEFEL-Filename` con nombre codificado, `Content-Type` acorde al archivo y `If-Match` global. Descarga añadiendo `/{attachment_id}`. Límite de carga por solicitud de 10.000.000 bytes.
- Sincronización: recargar lecturas autorizadas al recuperar conectividad y después de `409`. Guardar cada cambio junto a la revisión de la lectura. Para gastos con confirmación incierta, conservar la misma `Idempotency-Key` y los mismos argumentos al reconciliar. El servidor rechaza claves reutilizadas con otro contenido. Avance, bitácora y adjuntos requieren revisar historial o listado antes de repetir un envío incierto.

## Sodimac · consulta y registro manual

`search_sodimac_references(query, limit=30)` busca por SKU o identificador de producto exacto en las referencias guardadas. Acepta entre 1 y 100 resultados y devuelve `{mode:"manual", live_status:"not_configured", references:[...]}`. Cada coincidencia incluye recurso, origen, URL, presentación, precio informado, conversión y fecha de registro. Una lista vacía indica ausencia de referencias guardadas. [Sodimac Empresas](https://empresas.sodimac.cl/sodimac-cl/myaccount/content/termsandconditions/) permite buscar y cotizar manualmente. [Seller Center](https://developers.falabella.com/docs/getting-started) documenta la API del catálogo de vendedores. La consulta automatizada de precios de venta requiere una fuente autorizada aún sin configurar.

Para actualizar bajo demanda, el usuario consulta el precio publicado y registra una nueva observación con `record_price_reference`. Para comparar y aplicar un costo, registrar la oferta con `record_supplier_offer`, origen y fecha de consulta real, presentación y base tributaria. Usar `supplier_offers` y `supplier_offer_impact` antes de confirmar `apply_supplier_offer` con permiso de catálogo y revisión global. El historial y los emitidos conservan sus importes. Validación fallida devuelve `422`; una revisión obsoleta devuelve `409`. El cliente muestra el fallo de consulta del proveedor o la falta de un valor verificable sin guardar un supuesto precio.

## Contrato coordinado A/B · Duplicación de presupuestos

- `duplicate_budget(source_bid: int, date: string)` es un método de `POST /v1/call`. Requiere sesión de Propietario o Cargo Mayor y `If-Match` con la revisión global capturada al abrir el diálogo. La fecha nueva es explícita y usa `YYYY-MM-DD`. Respuesta 200 con el ID entero del borrador.
- Genera un código institucional nuevo, conserva obra y cantidades y toma una fotografía de los APU y precios de catálogo vigentes. Si existe un cliente enlazado, usa sus datos vigentes y exige que siga activo. Si el origen tenía nombre libre, lo conserva. La copia omite estado de emisión, PDF, totales congelados y vínculo al proyecto. No es una revisión documental.
- Una partida, APU, recurso o cliente enlazado que ya no esté disponible devuelve 422 y revierte todo el borrador. Se devuelve 403 si el rol no tiene alcance comercial y 409 si la revisión global es obsoleta. Si se pierde la respuesta, verificar si la copia existe antes de reenviar.

Ejemplo de datos sintéticos: `{"method":"duplicate_budget","args":[17,"2026-12-03"]}`. Si se pierde la respuesta, el cliente conserva en el equipo un marcador por servidor, cuenta y presupuesto de origen; bloquea el reintento y solicita revisar los registros nuevos, incluso después de volver a abrir la aplicación. Esta conciliación manual no garantiza idempotencia entre cuentas o dispositivos ni cuando se pierde el almacenamiento local. La versión comunicada por `/health` no identifica el commit: no distribuir este cliente hasta verificar que el backend desplegado admite el método.

## Creación e historial de revisiones de presupuestos

La creación y la consulta del historial del requisito 18 están habilitadas en `POST /v1/call`. Ambas requieren permiso comercial.

- `create_budget_revision(source_bid, date)` exige `If-Match` con la revisión global y una fecha `YYYY-MM-DD`. Devuelve el ID del borrador, con código institucional único y cantidades, unidades, precios y composiciones copiados del emitido. El cliente exige reconciliación manual ante una respuesta incierta.
- `budget_revision_history(bid)` devuelve la familia ordenada por ID, con los campos `id`, `code`, `date`, `status`, `issued_at`, `parent_id`, `created_at` y `created_by`. La entrada original tiene `parent_id: null`.
- `add_line` conserva el precio unitario y la composición guardados al editar una partida incluida en un borrador de revisión. Una partida nueva usa el catálogo vigente. `update_revision_quantity` es una operación interna de dominio. Las operaciones rechazadas devuelven `403` por falta de permiso, `409` por revisión obsoleta o `422` por argumentos o estado incompatibles.
- La emisión de una corrección genera su propio PDF. El vínculo adicional documentado en [Proyectos y presupuestos asociados](#proyectos-y-presupuestos-asociados) permite mostrar otra revisión en la misma obra sin cambiar la base de cálculo. El servidor rechaza enviar un presupuesto adicional para crear otra obra. Los borradores paralelos, el código comercial que se muestra y la sustitución de la base requieren acuerdo en [#51](https://github.com/bastiiiuuu/SEFEL/issues/51).

> Contrato compartido. El código en `backend/src/api_server.py` y las pruebas enlazadas acreditan el comportamiento del commit seleccionado.
> Base URL: `https://<dominio>/v1` (ej. `https://sefel.duckdns.org/v1`)

---

## Autenticación

### `POST /v1/login`
**Request:**
```json
{
  "name": "string (1-60 chars)",
  "password": "string (max 128 chars)",
  "second_factor": "string opcional (máximo 32 caracteres)"
}
```
**Response (200):**
```json
{
  "token": "string (URL-safe, 32 bytes)",
  "account": "string",
  "expires_in": 1800
}
```
**Errors:** 401 (credenciales inválidas/bloqueo), 422 (validación), 429 (rate limit)

### `POST /v1/logout`
**Headers:** `Authorization: Bearer <token>`
**Response (200):** `{"closed": true}`
**Errors:** 401 (sesión inválida/expirada)

---

## Llamadas RPC — `POST /v1/call`

Todas las operaciones de negocio usan este endpoint único.

**Headers:**
- `Authorization: Bearer <token>` (obligatorio)
- `If-Match: <revision>` (obligatorio para escrituras — control de concurrencia optimista)

**Request:**
```json
{
  "method": "string (nombre del método)",
  "args": [],           // array, max 15 elementos
  "kwargs": {}          // object, max 15 claves
}
---

## Métodos de Lectura (`ALLOWED` ∩ solo lectura)

| Método | Args | Kwargs | Permiso | Descripción |
|--------|------|--------|---------|-------------|
| `allowed` | `[permission: string]` | — | `business` | Verifica si el perfil actual tiene un permiso |
| `role` | — | — | `business` | Devuelve el rol del usuario actual |
| `resources` | `[search?, category?]` | — | `business` | Lista recursos con filtros |
| `contacts` | `[kind: 'Cliente'\|'Proveedor', search?]` | — | `business` | Lista contactos |
| `items` | — | — | `business` | Lista partidas (con `apu_count`) |
| `apus` | — | — | `business` | Lista APU catálogo |
| `apu_breakdown` | `[aid: int]` | — | `business` | Composición de un APU |
| `apu_template_cost` | `[aid: int]` | — | `business` | Costo unitario APU (template) |
| `apu_cost` | `[iid: int]` | — | `business` | Costo unitario partida (con factores) |
| `breakdown` | `[iid: int]` | — | `business` | Breakdown completo partida (todos APU × factor) |
| `item_apus` | `[iid: int]` | — | `business` | APU asociados a una partida |
| `apu_items` | `[aid: int]` | — | `business` | Partidas que usan un APU |
| `budget_summaries` | — | — | `business` | Resúmenes de presupuestos |
| `budget` | `[bid: int]` | — | `business` | Detalle presupuesto |
| `lines` | `[bid: int]` | — | `business` | Líneas de presupuesto (con subtotal congelado si emitido) |
| `total` | `[bid: int]` | — | `business` | Total presupuesto |
| `projects` | — | — | `business` | Lista proyectos |
| `cost_summary` | `[pid: int]` | — | `business` | Control costos proyecto |
| `expenses` | `[pid: int]` | — | `business` | Gastos reales proyecto |
| `commitments` | `[pid: int]` | — | `business` | Compromisos proyecto |
| `company` | — | — | `company` | Datos empresa |
| `accounts` | — | — | `security` | Lista cuentas (solo admin) |
| `security_events` | — | — | `security` | Últimos 200 eventos auditoría |
| `revision` | — | — | `business` | Revisión actual (para If-Match) |
| `document_bytes` | `[bid: int]` | — | `business` | PDF bytes (genera en servidor si no existe) |
| `customer_document` | `[bid: int]` | — | `business` | Datos para generar PDF |

### Métodos académicos (lectura)
| Método | Args | Permiso | Descripción |
|--------|------|---------|-------------|
| `apu_components` | — | `business` | Componentes APU (legacy) |
| `item_apus` | — | `business` | Ver `item_apus` arriba |

---

## Métodos de Escritura (`WRITES`)

| Método | Args | Kwargs | Permiso | Descripción |
|--------|------|--------|---------|-------------|
| `save_resource` | `[code, name, category, unit, price, active?, rid?, supplier_id?]` | — | `catalog` | Crear/editar recurso |
| `remove_catalog_record` | `["resources", "items" o "apu_catalog", id]` | — | `catalog` | Elimina sin dependencias o desactiva si existen o no pueden descartarse; devuelve `deleted` y `deactivated`. Los APU sin identificador en fotografías históricas se conservan. |
| `save_item` | `[code, name, description, unit, active?, iid?, create_apu?]` | — | `catalog` | Crear/editar partida |
| `set_apu_component` | `[aid, rid, consumption]` | — | `catalog` | Agregar/editar recurso en APU |
| `remove_apu_component` | `[aid, rid]` | — | `catalog` | Quitar recurso de APU |
| `save_apu` | `[code, name, unit, active?, aid?]` | — | `catalog` | Crear/editar APU catálogo |
| `link_apu` | `[iid, aid, factor?]` | — | `catalog` | Asociar APU a partida |
| `unlink_apu` | `[iid, aid]` | — | `catalog` | Desasociar APU de partida |
| `save_budget` | `[code, date, project, client, bid?, client_id?]` | — | `business` | Crear/editar presupuesto borrador |
| `delete_draft_budget` | `[bid]` | — | comercial | Elimina un borrador sin partidas ni otras dependencias; requiere revisión global y conserva emitidos y documentos |
| `add_line` | `[bid, iid, quantity]` | — | `business` | Agregar/actualizar línea presupuesto |
| `remove_line` | `[bid, lid]` | — | `business` | Quitar línea presupuesto |
| `issue` | `[bid]` | — | `business` | Emitir presupuesto (congela precios) |
| `mark_sent` | `[bid]` | — | comercial | Registra el envío del presupuesto base y actualiza su proyecto existente o crea uno. Un reintento con `If-Match` vigente confirma el envío sin agregar otro evento. |
| `advance_project` | `[pid, new_state]` | — | `business` | Avanzar estado proyecto |
| `set_allocations` | `[pid, values: {category: amount}]` | — | `catalog` | Definir presupuesto interno |
| `add_expense` | `[pid, category, date, description, value, reference?, commitment_id?]` | — | `business` | Registrar gasto. Las solicitudes de Terreno quedan pendientes |
| `void_expense` | `[pid, eid, reason]` | — | `business` | Retirar un pendiente propio de Terreno o anular un gasto con permiso comercial |
| `add_commitment` | `[pid, category, description, value]` | — | `business` | Registrar compromiso |
| `close_commitment` | `[pid, cid, reason]` | — | `business` | Cerrar compromiso |
| `save_contact` | `[kind, code, name, tax_id?, email?, phone?, address?, active?, cid?]` | — | `catalog` | Crear/editar contacto |
---

## Métodos Extra (`EXTRA` — requieren permisos específicos)

| Método | Args | Permiso | Descripción |
|--------|------|---------|-------------|
| `load_demo` | — | `catalog` | Carga datos DEMO (solo BD vacía) |
| `backup` | — | `backup` | Descarga backup SQLite (bytes) |
| `revision` | — | `business` | Ver revisión actual |
| `ip_blocks` | — | `security` | Ver IPs bloqueadas |
| `block_ip` | `[ip: string]` | `security` | Bloquear IP 8h |
| `unblock_ip` | `[ip: string]` | `security` | Desbloquear IP |

---

## Esquemas de Datos (Wire Format)

### Decimal
```json
{"$decimal": "12345.67"}
```

### Bytes (PDF)
```json
{"$bytes": "JVBERi0xLjQK..."}
```

### Resource
```json
{
  "id": 1,
  "code": "REC-000001",
  "name": "Perfil de acero",
  "category": "Material",
  "unit": "kg",
  "price": "2000.00",
  "active": 1,
  "supplier_id": 5
}
```

### Item (Partida)
```json
{
  "id": 1,
  "code": "PAR-000001",
  "name": "Estructura metálica",
  "description": "Descripción...",
  "unit": "m²",
  "active": 1,
  "apu_id": 1,
  "apu_count": 1
}
```

### APU (Catálogo)
```json
{
  "id": 1,
  "code": "APU-000001",
  "name": "Estructura metálica",
  "unit": "m²",
  "active": 1
}
```

### APU Breakdown Row
```json
{
  "id": 1,
  "code": "REC-000001",
  "name": "Perfil de acero",
  "category": "Material",
  "unit": "kg",
  "consumption": "5.0",
  "price": "2000.00",
  "partial": "10000.00",
  "active": 1,
  "apu_code": "APU-000001",
  "apu_name": "Estructura metálica"
}
```

### Budget Summary
```json
{
  "id": 1,
  "code": "PRE-000001",
  "date": "2026-11-27",
  "project": "Edificio Central",
  "client": "Cliente S.A.",
  "status": "En elaboración",
  "total": "220000.00"
}
```

### Budget Line
```json
{
  "id": 1,
  "budget_id": 1,
  "item_id": 1,
  "code": "PAR-000001",
  "name": "Estructura metálica",
  "unit": "m²",
  "quantity": "10",
  "unit_price": "22000.00",
  "breakdown": "[{\"id\":1,\"code\":\"REC-000001\",...}]",
  "subtotal": "220000.00"
}
```

### Project
```json
{
  "id": 1,
  "budget_id": 1,
  "code": "PRE-000001",
  "project": "Edificio Central",
  "client": "Cliente S.A.",
  "state": "Proyecto Aprobado",
  "project_code": "OBR-000001",
  "updated_at": "2026-11-27T10:00:00+00:00"
}
```

### Cost Summary Row
```json
{
  "category": "Material",
  "planned": "100000.00",
  "actual": "50000.00",
  "balance": "50000.00",
  "committed": "10000.00",
  "available": "40000.00"
}
```

### Expense
```json
{
  "id": 1,
  "project_id": 1,
  "category": "Material",
  "date": "2026-11-27",
  "description": "Compra acero",
  "reference": "Factura 123",
  "amount": "50000.00",
  "account": "usuario",
  "created_at": "2026-11-27T10:00:00+00:00",
  "void_reason": null,
  "voided_at": null
}
```

### Commitment
```json
{
  "id": 1,
  "project_id": 1,
  "category": "Material",
  "description": "Pedido acero",
  "amount": "100000.00",
  "account": "usuario",
  "created_at": "2026-11-27T10:00:00+00:00",
  "closed_reason": null,
  "closed_at": null,
  "paid": "0.00",
  "outstanding": "100000.00"
}
```

### Contact
```json
{
  "id": 1,
  "kind": "Cliente",
  "code": "CLI-000001",
  "name": "Cliente S.A.",
  "tax_id": "76123456-7",
  "email": "contacto@cliente.cl",
  "phone": "+56 2 1234 5678",
  "address": "Av. Principal 123",
  "active": 1
}
```

### Company
```json
{
  "name": "SEFEL Ingeniería & Construcción",
  "tax_id": "76123456-7",
  "email": "contacto@sefel.cl",
  "phone": "+56 2 1234 5678",
  "address": "Av. Siempre Viva 742"
}
```

### Account
```json
{
  "name": "usuario",
  "role": "Cargo Mayor",
  "failures": 0,
  "locked_until": 0
}
```

### Security Event
```json
{
  "id": 1,
  "at": "2026-11-27T10:00:00+00:00",
  "account": "usuario",
  "device": "DESKTOP-ABC",
  "origin": "192.168.1.100",
  "app": "SEFEL API 1.8.0-rc5",
  "event": "guardar presupuesto",
  "result": "correcto",
  "detail": "bid=1"
}
```

---

## Códigos de Estado HTTP

| Código | Significado |
|--------|-------------|
| 200 | OK |
| 401 | No autenticado / sesión expirada |
| 403 | Sin permiso / operación prohibida (ej. forjar PDF) |
| 404 | Método RPC no existe |
| 409 | Conflicto concurrencia (`If-Match` mismatch) |
| 413 | Body demasiado grande (>64KB) |
| 415 | Content-Encoding no soportado |
| 422 | Argumentos inválidos / validación fallida |
| 429 | Rate limit (login) |
| 500 | Error interno servidor |
| 503 | MariaDB agotó la espera del bloqueo antes de iniciar la operación |

---

## Propuesta B-029 para acordar con A

El módulo de backend restaura contraseñas de trabajadores activos con un código temporal. Las siguientes rutas y respuestas se proponen para la integración y aún no están disponibles en HTTP.

| Operación | Entrada | Permiso y respuesta |
|---|---|---|
| `issue_password_reset` por `POST /v1/call` | `args: [worker_id]` | `security` y `If-Match` vigente. Solo el propietario puede emitir códigos para perfiles técnicos. Devuelve `{ code, expires_at }` para entrega privada al trabajador. |
| `POST /v1/password-reset` | `{ code, new_password }` | Código temporal válido. Devuelve `200` con `{"reset":true}` después del cambio. Los códigos vencidos, usados o inválidos tienen el mismo error `422`. Aplicar límites por origen y globales antes de consultar el código y devolver `429` cuando corresponda. |

El código se muestra una vez al administrador autorizado y vence en 15 minutos. Se propone entrega por un canal privado verificado. La propuesta conserva la inscripción TOTP y la recuperación del propietario por consola. Los códigos, contraseñas y huellas quedan fuera de registros y respuestas de error.

## Health Check

### `GET /health`
**Response (200):**
```json
{"service": "SEFEL", "version": "1.8.0-rc5"}
```

Este endpoint público confirma que el proceso HTTP responde. Para verificar disponibilidad funcional durante la aceptación, comprueba una operación autorizada que lea MariaDB y valídala junto con las migraciones requeridas. En el ensayo local, `GET /health` devolvió 200 tanto con MariaDB activa como detenida. La consulta autenticada `active_project_financials` pasó de 200 a 500 con un error genérico y un identificador de diagnóstico.

La versión pública puede permanecer igual entre compilaciones. En el manifiesto de entrega, registra la versión, el commit Git, la fecha UTC de compilación o de preparación, la versión del esquema, las migraciones comprobadas y un identificador del entorno. Añade el SHA-256 del binario al generarlo. Conserva la evidencia de diagnóstico detallada en el registro de homologación autorizado. A coordina los campos de la pantalla Acerca de SEFEL.

| Campo | Ensayo del backend en laboratorio |
|---|---|
| Versión publicada | `1.8.0-rc5` |
| Fuente ensayada | Candidato local `747ddc7`, árbol `7b9c216` |
| Preparación de la evidencia | `2026-12-17T14:04:06Z` |
| Datos | MariaDB `11.4.13`, esquema `6`, estructuras de `016` y `017` comprobadas |
| Entorno | `laboratorio-mariadb-loopback`, ejecución desde la fuente |

---

## Notas de Implementación para Frontend

1. **Cliente HTTP centralizado**: Un solo servicio (`api.ts`) que maneja auth, tokens, `If-Match`, reintentos seguros (solo GET), timeouts, cancelación.
2. **Tokens**: Almacenar en memoria (no localStorage). Renovar en login. Limpiar en logout/expiración.
3. **Revisión (Optimistic Lock)**:
   - Leer `X-SEFEL-Revision` en cada respuesta.
   - Enviar `If-Match` en toda escritura (`WRITES`).
   - En 409: refrescar datos, mostrar diff, permitir reintento manual.
4. **Decimal**: Usar librería `decimal.js` o `big.js` en frontend. **Nunca** `number` para dinero.
5. **Fechas**: ISO 8601 (`YYYY-MM-DD` para fechas, `YYYY-MM-DDTHH:mm:ssZ` para timestamps).
6. **Rate limiting**: Respetar `Retry-After` en 429.
7. **PDF**: `document_bytes` genera en servidor. Cliente solo recibe bytes y guarda/abre.
8. **Errores**: Mostrar `detail` del response al usuario. Log técnico en consola.
| `set_supplier` | `[rid, cid]` | — | `catalog` | Asociar proveedor a recurso |
| `save_company` | `[name, tax_id?, email?, phone?, address?]` | — | `company` | Guardar datos empresa |
| `create_account` | `[name, password, role]` | — | `security` | Crear cuenta (solo admin) |
| `block_account` | `[name]` | — | `security` | Bloquear cuenta por ocho horas. Solo el propietario gestiona el bloqueo de cuentas administrativas. |
| `unblock_account` | `[name]` | — | `security` | Desbloquear cuenta. Solo el propietario gestiona el desbloqueo de cuentas administrativas. |
```

**Response (200):**
- Body: resultado codificado con `wire.encode()` (Decimal → `{"$decimal": "..."}`, bytes → `{"$bytes": "base64"}`)
- Header: `X-SEFEL-Revision: <int>` — revisión actual del audit log

**Errors:**
- 401: sesión expirada/inválida
- 403: sin permiso (`PermissionError` en backend)
- 404: método no permitido
- 409: conflicto de concurrencia (`If-Match` no coincide)
- 422: argumentos inválidos (`ValueError` en backend)
- 500: error interno servidor
## Registro y alcance por proyecto

`POST /v1/register` recibe `rut`, `first_name`, `last_name`, `email` y `password`. El RUT requiere guion y dígito verificador. La respuesta 202 es un acuse genérico, sin credenciales de sesión ni confirmación de la existencia de una cuenta. Administración verifica solicitudes mediante `worker_records` y resuelve con `review_worker`. El campo legado `invitation` sigue aceptado para compatibilidad. Un error de validación devuelve 422 y el límite de solicitudes devuelve 429.

Cuando está habilitado el cifrador TOTP, los perfiles administrativos requieren un código vigente o uno de recuperación. Un rechazo de segundo factor devuelve 401. Las escrituras administrativas requieren revisión vigente y autorización del servidor. La asignación de proyectos se gestiona con `set_project_assignment` y se consulta con `project_assignments`. Terreno se filtra por alcance de proyecto incluso si conoce el identificador. Confirmar argumentos y casos negativos en `test_workers.py`, `test_admin_totp.py` y `test_project_costs.py` antes de cambiar el contrato.

### Contrato de Asignación de Proyectos (`A-003` / `B-002`)

1. **Consultar asignaciones de un proyecto (`POST /v1/call`, `method: "project_assignments"`)**
   - **Permiso:** Exclusivo del propietario (`Administrador principal`). Cualquier otro perfil recibe HTTP `403`.
   - **Argumentos:** `args: [pid]` (`pid`: entero positivo de proyecto).
   - **Respuesta (200):** Lista ordenada de trabajadores activos con perfil `Jefe de Terreno`:
     `[{ "worker_id": int, "rut": str, "first_name": str, "last_name": str, "email": str, "account": str, "assigned": 0 | 1 }]`
   - **Errores:** `401` sesión inválida, `403` sin permiso de propietario, `422` `pid` inválido o proyecto inexistente.

2. **Asignar o revocar acceso a proyecto (`POST /v1/call`, `method: "set_project_assignment"`)**
   - **Permiso:** Exclusivo del propietario (`Administrador principal`) + cabecera `If-Match` vigente.
   - **Argumentos:** `args: [pid, worker_id, assigned]` (`pid: int`, `worker_id: int`, `assigned: bool`).
   - **Respuesta (200):** `true`. Revoca o habilita de forma inmediata en sesiones ya autenticadas del trabajador.
   - **Errores:** `403` sin permiso, `409` revisión `If-Match` obsoleta, `422` trabajador inactivo o no perteneciente al rol `Jefe de Terreno`.

### Acuerdos entre A y B

En el PR vincular requisito, endpoint o RPC, método, campos y tipos wire, perfiles y alcance, errores, revisiones, compatibilidad, ejemplos sintéticos y pruebas. Implementar de forma compatible cuando los componentes se distribuyan en momentos distintos.

## Comprobantes y documentos privados

Los requisitos 29 y 77 comparten validación y almacenamiento por segmentos. El dominio ofrece comprobantes asociados a un gasto y documentos asociados directamente a la obra. El cliente y las rutas siguientes se integraron en el PR #150. Está pendiente la homologación comercial.

- Colecciones de archivos en `/v1/projects/{pid}/documents` y `/v1/projects/{pid}/expenses/{eid}/receipts`, con listado, carga y descarga por ID de archivo. En los comprobantes se valida que el gasto pertenezca a la obra de la solicitud. La carga requiere `If-Match`. Cada lectura y escritura comprueba la sesión y el alcance vigente del proyecto.
- El listado devuelve identificación, nombre, tipo, tamaño, autor, fecha y SHA-256. La descarga devuelve los bytes verificados como adjunto con caché privada deshabilitada y tipo de contenido explícito. El límite de carga es 10 000 000 bytes por solicitud. Los formatos validados son JPEG, PNG y PDF. La reanudación de un envío idéntico devuelve el ID previo solo cuando su contenido almacenado coincide con el tamaño y la huella registrados. Si la verificación falla, el dominio devuelve un error de integridad y conserva el registro.
- Las obras finalizadas y los gastos anulados conservan sus archivos para lectura. La API devuelve `401` sin sesión, `403` fuera de permiso, `409` por revisión obsoleta, `413` por tamaño y `422` para formato inválido o cuando el archivo o gasto no pertenece al registro consultado. La carga transmite bytes en el cuerpo y el nombre codificado en UTF-8 con percent encoding en `X-SEFEL-Filename`. Antes de desplegar, verificar que el proxy permita el límite indicado y que estén aplicadas las migraciones 005 y 010.

## Comparación manual de ofertas · candidato local

El candidato expone el registro, comparación y selección mediante RPC autenticado. Las escrituras exigen If-Match; el cliente muestra el impacto antes de confirmar y exige revisión ante una respuesta incierta. La integración y homologación comercial siguen pendientes.

- `record_supplier_offer(resource_id, supplier_id, sku, source, observed_on, package_quantity, package_unit, published_price, currency, price_basis, terms)` guarda la oferta sin modificar el catálogo. Fecha `YYYY-MM-DD`, importes decimales y base `neto`, `total` o `sin_confirmar` declarada por el usuario. La fuente se guarda como texto.
- `supplier_offers(resource_id)` devuelve los grupos comparables por moneda, base y unidad objetivo. El costo seleccionable es CLP con unidad compatible, base confirmada y proveedor y recurso activos. `supplier_offer_impact(resource_id, offer_id)` muestra el efecto con los datos actuales. Se conservan los importes declarados sin inferir impuestos ni convertir monedas.
- `apply_supplier_offer(resource_id, offer_id, expected_unit, expected_current_price, reason)` confirma una oferta y devuelve el ID del cambio. Actualiza el recurso y registra precio anterior, nuevo, proveedor, autor, fecha, fuente y motivo en una transacción. `resource_price_changes(resource_id)` consulta este historial, incluidas las ediciones manuales que cambian precio o unidad. Presupuestos existentes conservan sus partidas guardadas.
- Se propone permiso de catálogo y `If-Match` en las escrituras. Respuestas `403` para roles excluidos, `409` con revisión obsoleta y `422` para entradas incompatibles. Quedan por acordar el formato de confirmación, el tratamiento comercial de bases declaradas y el nivel de detalle visible por rol.

## Propuesta para revisión de A · Vigencia de cotizaciones

El requisito 19 fija 30 días iniciales configurables. El servicio guarda la vigencia solo cuando se confirma en la emisión. El contrato y los efectos en transiciones se coordinan en el issue #55.

- Consultas RPC habilitadas: `quote_validity_days`, `quote_validity` y `expiring_quotes`, con permiso comercial validado en backend y fecha/margen explícitos; no cambian estados ni documentos. Las escrituras de vigencia no están habilitadas por este cambio.
- `quote_validity_days()` devuelve el plazo actual. `set_quote_validity_days(days)` lo modifica con el permiso de empresa existente. La confirmación `issue_quote_with_validity(bid, valid_from, expected_days)` requiere permiso comercial. Usa la fecha explícita `YYYY-MM-DD` y verifica que el plazo coincida con el revisado por el usuario. Propone días de calendario y cuenta el primer y último día como vigentes. El PDF usa las fechas guardadas al emitir.
- `quote_validity(bid, as_of, warning_days)` devuelve estado de consulta, fechas y días restantes si existe el período. `expiring_quotes(as_of, warning_days)` devuelve las próximas a vencer e incluye el estado actual de la obra si existe. La fecha de consulta y el margen del aviso son explícitos. Los emitidos previos aparecen con `sin_vigencia_registrada`.
- Las escrituras propuestas usan `If-Match` y verifican el plazo confirmado dentro de la transacción. Las consultas calculan un estado de vigencia y conservan los estados financieros y operativos. Queda por acordar con A el origen de la fecha de inicio, el margen mostrado y las operaciones permitidas al vencer.

## Aprobación de gastos de Terreno

El requisito 28 excluye los gastos pendientes del costo real. `expenses(pid)` conserva sus campos y añade `review_status`, `reviewed_by`, `reviewed_at`, `review_reason` y `commitment_id`. El estado es `registrado` para movimientos reconocidos sin etapa de revisión, `pendiente`, `aprobado`, `rechazado` o `anulado`.

- La operación `review_expense(pid, eid, decision, reason)` acepta `aprobado` o `rechazado` y devuelve el resultado de la revisión. El rechazo exige motivo. Requiere Propietario o Cargo Mayor, una cuenta distinta del autor del gasto y la revisión vigente en `If-Match`. Una decisión se registra una sola vez y conserva autor y fecha.
- El saldo del compromiso se consulta al ingresar y se valida de nuevo dentro de la transacción de aprobación. Mientras el gasto está pendiente no suma al gasto real ni se cuenta como pago. Las reglas de reserva para pendientes se coordinan en el issue #59. La obra conserva lectura del historial. Para finalizarla se resuelven sus gastos pendientes.
- Respuestas `403` fuera de permiso o al intentar revisar un gasto propio, `409` para `If-Match` obsoleto y `422` si el gasto o compromiso ya no admite la decisión. El RPC y la interfaz se integraron en el PR #144. La puesta en servicio requiere comprobar compatibilidad y homologar la migración y la reversión.

## Reintentos de altas financieras

El issue #64 documenta la duplicación de gastos y compromisos si el cliente pierde la confirmación y reintenta con una nueva revisión. El dominio ofrece `add_expense_once` y `add_commitment_once`; el RPC acepta una clave por alta lógica cuando el servidor acredita `client_capabilities` con `financial-idempotency-v1`.

- El cliente conserva la clave entre reintentos del mismo registro. La cabecera es `Idempotency-Key`, con un valor aleatorio de 16 a 128 caracteres ASCII alfanuméricos, guiones o guiones bajos. El resultado se vincula a la cuenta, operación y datos normalizados. La misma clave con el mismo contenido devuelve el ID previo. Con contenido distinto devuelve `409`.
- Tras validar sesión y permiso vigente de proyecto, el servidor puede recuperar una confirmación coincidente aunque haya cambiado la revisión global. Un alta nueva sigue requiriendo la precondición `If-Match`. Un fallo revierte juntos el movimiento y su confirmación. Se conserva la independencia de otras cuentas y operaciones.
- El cliente guarda solamente la clave aleatoria por servidor, cuenta, proyecto y tipo en almacenamiento local; conserva los datos del formulario únicamente en memoria. Tras reiniciar, exige revisar movimientos antes de otra alta. La confirmación se conserva en respaldos completos; la recuperación de una copia empresarial sanitizada no conserva estas claves y exige conciliación manual. No se aplica eliminación automática. La implementación de dominio admite recuperar un ID existente con permiso de lectura en un proyecto finalizado; los nuevos movimientos siguen bloqueados en ese estado.

### Contrato de Centro de Monitoreo (`A-005` / `B-005`)

- **Endpoint:** `POST /v1/call` con `method: "system_metrics"`, `args: []`.
- **Permiso:** Exclusivo de perfiles administrativos (`security`: `Administrador` o `Administrador principal`). Otros perfiles reciben HTTP `403`.
- **Regla de aislamiento comercial:** El endpoint **no** incluye conteos comerciales de proyectos ni de presupuestos para no exponer información comercial al perfil `Administrador` técnico.
- **Respuesta (200):** Cada bloque incluye explícitamente `"status": "available" | "unavailable"` (cuando un dato externo no está disponible o no corresponde al proceso restringido, se informa `"unavailable"` y `"reason"` sin inventar valores):
  - `service`: `{ status, version, engine }`
  - `database`: `{ status, audit_revision, users, locked_accounts, pending_workers }`
  - `sessions`: `{ status, active_sessions, blocked_ips }`
  - `backup`: `{ status: "available", latest_file, size_bytes, sha256_present, modified_epoch }` o `{ status: "unavailable", reason }`
    - Se consideran snapshots SQLite y volcados nativos MariaDB publicados con marca SHA-256 de formato válido. La marca presente no significa que se haya calculado la huella ni verificado la restauración. Los enlaces y puntos de redirección se excluyen. La visibilidad depende de la configuración y permisos efectivos del servicio.
    - Para `available`, selecciona el último SQLite de SEFEL con fichero SHA-256 legible, de formato válido y fechado al mismo tiempo o después de la copia. Las copias parciales quedan fuera. `sha256_present` acredita la presencia de esa marca. El cotejo de la huella del contenido se realiza como parte del procedimiento de restauración.
  - `host_resources`: `{ status: "unavailable", reason }` (métricas de VPS reservadas al operador A)
- **Errores:** `401` sesión inválida, `403` sin permiso `security`, `422` argumentos inesperados.

### Integración A-003 / B-002 pendiente de confirmación

A necesita cargar asignados antes de ofrecer cambios de acceso. Propuesta para B: `project_assignment_ids(pid)` devuelve un arreglo de IDs de expediente activos de Jefe de Terreno. Contrastar con `worker_records` para mostrar los nombres al propietario. A usará la revisión devuelta en `X-SEFEL-Revision` en `set_project_assignment(pid, worker_id, assigned)`. La consulta y la escritura son exclusivas del propietario. Documentar 403 para roles excluidos, 422 para proyecto o asignación inválida y 409 para escritura con revisión vencida. Volver a consultar después de una mutación y después de un 409. No inferir permisos de edición de la visibilidad de un botón. B debe confirmar el contrato y pruebas antes de activar la interfaz.

### Contrato de Comparador y Referencias de Precios (`B-004`)

- **Consultar historial de precios referenciales (`POST /v1/call`, `method: "price_references"`)**
  - **Permiso:** `business`.
  - **Argumentos:** `args: [resource_id]` (`int`).
  - **Respuesta (200):** Lista ordenada por `observed_at DESC, id DESC` con `{ id, resource_id, source, product_id, sku_id, url, package_quantity, package_unit, target_unit, price_clp, normalized_unit_price, observed_at }`.
- **Registrar referencia controlada (`POST /v1/call`, `method: "record_price_reference"`)**
  - **Permiso:** `catalog` (`Cargo Mayor` o `Administrador principal`) + cabecera `If-Match`. Nunca modifica `resources.price` ni presupuestos emitidos.
  - **Argumentos:** `args: [resource_id, source, product_id, sku_id, url, package_quantity, package_unit, price_clp]`.
  - **Validación:** La cantidad de presentación debe ser un decimal finito y positivo. Si la conversión excede la precisión de cálculo o redondea a cero con cuatro decimales, se devuelve `422` sin crear historial.
  - **Validaciones:** URL estricta `https://www.sodimac.cl/...`, precio entero `> 0`, conversión de unidad soportada hacia la unidad del recurso.
  - **Respuesta (200):** `{ id, resource_id, normalized_unit_price, observed_at }`.
- **Evaluar impacto económico (`POST /v1/call`, `method: "evaluate_price_impact"`)**
  - **Permiso:** `business`.
  - **Argumentos:** `args: [resource_id, candidate_unit_price]`.
  - **Validación:** El precio candidato debe ser un decimal finito y positivo. Entradas inválidas o fuera del rango calculable reciben `422`.
  - **Respuesta (200):** `{ resource_id, resource_code, current_master_price, candidate_unit_price, delta, affected_apus, affected_draft_budgets, issued_budgets_modified: 0 }`.
  - **Alcance:** Jefe de Terreno recibe los datos de catálogo y APU. Su campo `affected_draft_budgets` es una lista vacía. Los perfiles con alcance comercial pueden consultar los borradores afectados.
- **Errores:** `401`, `403` sin permiso, `409` revisión obsoleta, `422` URL/unidad/precio/recurso inválido.

### Contrato confirmado A / B-001 (Inactividad y administración de sesiones)

- **Cabecera de actividad explícita:** El cliente envía `X-SEFEL-User-Activity: 1` en `/v1/call` únicamente para operaciones iniciadas por el usuario (nunca en sondeos periódicos, refetch automático ni `/health`).
- **Expiración:** Inactividad inicial de **15 minutos (`900s`)**, configurable por el propietario entre `300s` y `1800s`, con tope absoluto de `1800s` desde el inicio de sesión. Ante vencimiento o revocación, la API devuelve HTTP `401`.
- **Actualización de instalaciones anteriores:** Si la sesión todavía carece de límite absoluto, su fecha tope queda en el menor plazo entre el vencimiento que ya tenía y 30 minutos desde la actualización. Los límites absolutos existentes se conservan.
- **Login (`POST /v1/login`):** Acepta cabecera opcional `X-SEFEL-Device` (sanitizada, máx. 60 caracteres) y devuelve `token`, `account`, `expires_in`, `idle_timeout` y `absolute_expires_in`.
- **Métodos RPC (`POST /v1/call`):**
  - `session_policy()` *(cualquier perfil autenticado)*: retorna `{ idle_seconds, min_idle_seconds, max_idle_seconds, absolute_seconds }`.
  - `set_session_policy(idle_seconds)` *(exclusivo del propietario + `If-Match`)*: valida `300 <= idle_seconds <= 1800` (422 si fuera de rango, 403 si no es propietario).
  - `active_sessions()` *(permiso `security`)*: retorna `[{ session_id, account, last_activity, expires, device }]` (`session_id` de 12 hex, sin exponer digests ni tokens). Excluye sesiones vencidas, revocadas por identidad, de cuentas inhabilitadas o bloqueadas y las que requieren un segundo factor ausente. El conteo de `system_metrics()` usa la misma selección.
  - `revoke_session(session_id)` *(permiso `security` + `If-Match`)*: revoca remotamente la sesión seleccionada.
## Importación de catálogos

El requisito 09 incorpora plantillas, vista previa y confirmación de Recursos, Partidas y APU. El transporte HTTP y la interfaz de vista previa se integraron en el PR #145.

- Transporte. `GET /v1/catalog/import/{catalog}/{format}/template` sirve la plantilla y `POST /v1/catalog/import/{catalog}/{format}/preview` recibe los bytes del archivo. `POST /v1/catalog/import/{catalog}/{format}/confirm` recibe los mismos bytes, el resumen de vista previa mediante `X-SEFEL-Import-SHA256` y `If-Match` de esa respuesta. Cada ruta de carga aplica el límite de archivo dedicado.
- Formatos iniciales `csv` UTF-8 y `xlsx` de una sola hoja, hasta 1 MiB (1 048 576 bytes) y 500 filas de datos. Los encabezados de Recursos son `nombre`, `categoría`, `unidad`, `precio`. Los de APU son `referencia`, `nombre`, `unidad`, `código recurso`, `consumo`. Los de Partidas son `referencia`, `nombre`, `descripción`, `unidad`, `código apu`, `factor`. La referencia de APU o Partida identifica un grupo dentro del archivo. El servidor asigna los códigos institucionales definitivos.
- Importar primero Recursos, luego APU y luego Partidas. Cada fila de APU apunta a un recurso activo. Cada fila de Partida apunta a un APU activo con la misma unidad. El servicio valida consumos y factores con las escalas vigentes. Una referencia puede agrupar varias relaciones. Las fórmulas o referencias inválidas se informan por número de fila.
- La vista previa devuelve filas o grupos normalizados, relaciones resueltas, errores por fila y el resumen de confirmación. La confirmación vuelve a validar dentro de una transacción y vincula el resumen a los identificadores resueltos. Un lote con errores se rechaza completo. El resultado de un lote válido identifica los registros, códigos y filas relacionadas que quedaron guardados. La detección de duplicados compara recursos sin proveedor asociado y coincidencias de datos y relaciones en APU y Partidas.
- Permiso de catálogo para acceder a la vista previa y confirmar. La API devuelve `401` sin sesión, `403` fuera del permiso, `409` con revisión obsoleta, `413` al superar el límite de bytes y `422` para archivo o confirmación inválidos. La homologación del cliente nativo y la comprobación del límite en el proxy se coordinan en [#98](https://github.com/bastiiiuuu/SEFEL/issues/98). Sigue pendiente acordar el tratamiento de recursos con proveedor.

## Recuperación de contraseña de trabajador · candidato

`issue_password_reset(worker_id)` exige permiso de seguridad, `If-Match`, cuenta distinta del emisor y protección de propietario y administrador técnico. Devuelve una sola vez un código temporal de 15 minutos. `POST /v1/password-reset` recibe `code` y `new_password`, limita intentos por dirección y globalmente, y canjea el código una sola vez. El cambio aumenta la época de identidad e invalida sesiones anteriores. Requiere la migración 013; no registrar códigos ni contraseñas. La cuenta propietaria se recupera por su mecanismo privado separado.

## Bitácora de obra · candidato local

`project_log(pid, before_id=null, limit=50)` devuelve las observaciones más recientes, con un máximo de 100 por página. El cursor `before_id` es nulo o un entero positivo de 64 bits con signo. El servidor devuelve `422` si el cursor es inválido. `add_project_log_entry(pid, body)` exige `If-Match` con la revisión global vigente; el servidor valida la sesión y el alcance actual de la obra. El texto admite entre 1 y 1000 caracteres imprimibles y saltos de línea. Las entradas conservan autor y fecha y son inmutables. Las obras finalizadas son de solo lectura. Ante una respuesta incierta, el cliente solicita actualizar y revisar antes de permitir otro envío; no reintenta automáticamente. La homologación comercial y la compatibilidad con el servidor desplegado siguen pendientes.

## Coherencia de totales de presupuesto

Los RPC `budget`, `lines` y `total` devuelven `X-SEFEL-Budget-Revision` para una fotografía transaccional de cabecera y líneas; el total se calcula desde esas líneas. El cliente bloquea escrituras si el total carece de revisión o difiere de la revisión de la cabecera y líneas; las recargas deben obtener las tres respuestas coherentes. El cliente actualizado requiere un backend que incluya esta cabecera en `total`; validar compatibilidad antes de distribuirlo o desplegarlo.

## Proyectos y presupuestos asociados

| Método | Argumentos | Respuesta | Alcance |
|---|---|---|---|
| `create_project` | `[name, client_id?]` | Identificador del proyecto | Escritura comercial |
| `assign_project_budget` | `[pid, bid]` | `{"assigned":true}` | Escritura comercial |
| `link_project_budget` | `[pid, bid]` | `{"linked":true,"financial_effect":false}` | Escritura comercial |
| `project_budget_links` | `[pid]` | Lista de presupuestos adicionales con `id`, `code`, `project` y `status` | Lectura del proyecto autorizado |
| `budget_project` | `[bid]` | `{"id":42,"project_code":"OBR-000042"}` o `null` | Lectura del proyecto autorizado |

Los identificadores de proyecto y presupuesto son enteros positivos. El cliente de `create_project` es opcional y puede ser `null`. El nuevo proyecto parte en `Sin presupuesto` y `projects()` devuelve `budget_id: null`, junto con su nombre y cliente.

Las escrituras exigen perfil comercial y el `If-Match` global vigente. Una revisión obsoleta devuelve 409. Terreno puede consultar las asociaciones de los proyectos que tiene asignados. `project_budget_links` devuelve 403 al consultar un proyecto ajeno y ordena los resultados por ID descendente. `budget_project` resuelve presupuestos base y adicionales y devuelve `null` cuando no encuentra una asociación accesible.

Asignar la base coloca el proyecto en `En elaboración` y conserva la revisión, los valores y el PDF del presupuesto. El envío requiere una base emitida con PDF y mueve el proyecto a `Enviado a cliente`. Antes de ese paso siguen bloqueados los gastos, los compromisos y los avances.

El vínculo adicional requiere una base y un proyecto abierto. Es informativo y conserva el cálculo financiero del presupuesto base. La misma familia puede vincularse al mismo proyecto y se rechaza una asociación que la reparta entre proyectos. Repetir la misma asignación de base o el mismo vínculo adicional es idempotente. Una revisión adicional de la misma familia permite enviar la base del proyecto. El presupuesto adicional no puede enviarse para crear otro proyecto.

## Avance físico por partida · candidato local

`project_progress(pid)` consulta las partidas del presupuesto asociado al proyecto autorizado y devuelve último avance explícito, observación, identificador de entrada y porcentaje general. El cálculo usa como peso la cantidad por el precio unitario histórico sin redondeo intermedio; no devuelve importes ni pesos. Sin partidas, sin información en alguna partida o con costo directo total cero, el resultado general es nulo. `add_project_progress(pid, line_id, progress, observation)` registra una medición histórica con `If-Match` global, comprueba la asignación vigente y rechaza partidas ajenas, valores fuera de 0–100 y proyectos finalizados. Las correcciones crean entradas nuevas. `project_progress_history(pid, before_id, limit)` ofrece historial paginado y autorizado sin cuentas ni importes. La interfaz conserva la edición ante un cambio y exige consultar el historial y confirmar su revisión tras una respuesta incierta.

El historial acepta `before_id` nulo o un entero positivo de 64 bits con signo. La API responde `422` cuando el cursor queda fuera de ese rango.

Requiere migración 015 y cliente/API compatibles. Los respaldos lógicos anteriores a la tabla se rechazan por defecto; existe preparación aislada con SHA-256 verificado independientemente, todavía sin homologación comercial; no se ha autorizado despliegue ni aceptado la ponderación comercial.

## Búsqueda global

`global_search(term)` requiere sesión y permiso empresarial. Acepta 2–100 caracteres imprimibles y devuelve hasta 20 coincidencias literales, alternando entre categorías autorizadas cuando hay coincidencias en varias. Los resultados incluyen tipo, identificador, código y nombre. Los contactos incluyen además su clase de cliente o proveedor.

Terreno consulta los catálogos y los proyectos asignados. La búsqueda exacta por código de obra conserva el mismo alcance. El Administrador técnico recibe `403`. Los perfiles comerciales pueden consultar además presupuestos y contactos. La búsqueda omite montos y conteos de registros no autorizados. El cliente abre el módulo correspondiente con el filtro por código.

### Identificador de diagnóstico HTTP

El servidor asigna `X-SEFEL-Request-ID` a las respuestas HTTP. En respuestas de error, el mismo identificador aparece en un registro técnico con la ruta parametrizada, hora, estado, duración y categoría. El identificador asignado por el servidor permite correlacionar el incidente sin registrar el cuerpo, las credenciales, los parámetros de URL ni el detalle de la excepción.

## Índice de productos Sodimac · candidato

La capacidad `sodimac-public-catalog-v2` habilita `GET /v1/sodimac/catalog-v2?q=...&offset=...`, con sesión comercial, búsqueda por nombre o SKU, 50 resultados por página, fecha de observación individual, conteo y avance por categoría. `POST` inicia el recorrido y `DELETE` solicita detenerlo; ambos requieren permiso de catálogo. El recorrido usa únicamente las categorías predefinidas, respeta robots.txt, no sigue redirecciones y conserva cada página ya guardada ante errores o interrupciones. Reanuda desde el último avance; al concluir, una nueva actualización inicia otro recorrido sin borrar observaciones anteriores.

El índice SQLite es una caché privada y prescindible de referencias externas, separada de los datos comerciales de MariaDB; no modifica recursos ni presupuestos. Se limita a 9.999 páginas por categoría y señala si se alcanza ese límite. Las páginas y sus precios cambian durante el recorrido: incluso al finalizar, la cobertura es estimada y las fechas individuales indican la antigüedad de cada observación. La selección de un precio solo prepara una oferta; aplicar el precio requiere revisar unidad, base e impacto mediante el flujo de autorización existente. Para operación continua sigue pendiente confirmar las condiciones de acceso y uso de la fuente.
