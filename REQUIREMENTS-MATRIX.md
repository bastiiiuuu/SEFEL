# REQUIREMENTS-MATRIX.md — Matriz de trazabilidad SEFEL 2.0

> Relaciona cada funcionalidad existente (RC5) con su implementación, permisos, endpoint API y prueba correspondiente.
> **No se inventan endpoints**. Solo lo comprobado en código fuente.

---

## Convenciones
- **Módulo**: Área funcional (Recursos, Partidas, APU, Presupuestos, Proyectos, Reportes, Admin, Sistema)
- **Funcionalidad**: Acción concreta del usuario
- **Permiso**: Perfil mínimo requerido (`Administrador`, `Cargo Mayor`, `Jefe de Terreno`)
- **Método Store**: Método en `core.py` / `academic_features.py` / `maria_store.py`
- **Endpoint API**: Método expuesto en `api_server.py` (`ALLOWED`/`WRITES`/`EXTRA`)
- **Prueba**: Archivo de test que la cubre (si existe)

---

## 1. Autenticación y Sesión

| Funcionalidad | Permiso | Método Store | Endpoint API | Prueba |
|---------------|---------|--------------|--------------|--------|
| Crear cuenta inicial (admin) | — (sin usuarios) | `Store.create_admin()` | `/v1/login` (primera vez) | `test_core.py::test_initial_account_no_default_and_not_overwritten` |
| Iniciar sesión | — | `Store.login()` | `POST /v1/login` | `test_api.py::test_expiry_logout_and_tokens_not_stored_plain` |
| Cerrar sesión | Cualquiera autenticado | `Store.logout()` | `POST /v1/logout` | `test_api.py::test_expiry_logout_and_tokens_not_stored_plain` |
| Verificar salud conexión | — | `RemoteStore.probe_health()` | `GET /health` | `test_remote_store.py` |
| Bloqueo por 3 intentos fallidos | — | `Store.login()` (interno) | `/v1/login` (429) | `test_core.py::test_login_lockout_survives_restart_and_expires` |
| Desbloqueo automático (8h) | — | `Store.login()` (interno) | `/v1/login` | `test_core.py::test_login_lockout_survives_restart_and_expires` |
| Expiración sesión (30 min) | — | `api_server.py` (session middleware) | `POST /v1/call` (401) | `test_api.py::test_expiry_logout_and_tokens_not_stored_plain` |
| Revocación token en logout | — | `RemoteStore.logout()` | `POST /v1/logout` | `test_api.py::test_expiry_logout_and_tokens_not_stored_plain` |

---

## 2. Usuarios y Permisos (Administración)

| Funcionalidad | Permiso | Método Store | Endpoint API | Prueba |
|---------------|---------|--------------|--------------|--------|
| Listar cuentas | `Administrador` | `Store.accounts()` | `call: accounts` | `test_roles.py`, `test_security_pentest.py` |
| Crear cuenta | `Administrador` | `Store.create_account()` | `call: create_account` | `test_core.py`, `test_roles.py` |
| Bloquear cuenta (8h) | `Administrador` | `Store.block_account()` | `call: block_account` | `test_roles.py` |
| Desbloquear cuenta | `Administrador` | `Store.unblock_account()` | `call: unblock_account` | `test_roles.py` |
| Ver eventos seguridad (últimos 200) | `Administrador` | `Store.security_events()` | `call: security_events` | `test_security_pentest.py` |
| Filtrar eventos (cuenta, evento, fecha) | `Administrador` | `Store.security_events()` + filtro local | `call: security_events` + filtro cliente | `test_ui_navigation.py` |
| Bloquear IP | `Administrador` | `api_server.py` (ip_blocks) | `call: block_ip` | `test_api.py` |
| Desbloquear IP | `Administrador` | `api_server.py` (ip_blocks) | `call: unblock_ip` | `test_api.py` |
| Ver IPs bloqueadas | `Administrador` | `api_server.py` (ip_blocks) | `call: ip_blocks` | `test_api.py` |

**Perfiles y permisos efectivos:**
| Perfil | `security` | `business` | `catalog` | `backup` | `company` |
|--------|------------|------------|-----------|----------|-----------|
| Administrador | ✅ | ✅ | ✅ | ✅ | ✅ |
| Cargo Mayor | ❌ | ✅ | ✅ | ✅ | ✅ |
| Jefe de Terreno | ❌ | ✅ | ❌ | ❌ | ❌ |

---

## 3. Datos de la Empresa

| Funcionalidad | Permiso | Método Store | Endpoint API | Prueba |
|---------------|---------|--------------|--------------|--------|
| Ver datos empresa | `company` (Cargo Mayor+) | `Store.company()` | `call: company` | `test_core.py` |
| Editar datos empresa | `company` (Cargo Mayor+) | `Store.save_company()` | `call: save_company` | `test_core.py` |

---

## 4. Contactos (Clientes / Proveedores)

| Funcionalidad | Permiso | Método Store | Endpoint API | Prueba |
|---------------|---------|--------------|--------------|--------|
| Listar clientes | `business` | `Store.contacts('Cliente')` | `call: contacts` | `test_core.py` |
| Listar proveedores | `business` | `Store.contacts('Proveedor')` | `call: contacts` | `test_core.py` |
| Buscar contactos (texto, RUT) | `business` | `Store.contacts(kind, search)` | `call: contacts` | `test_core.py` |
| Crear cliente | `catalog` (Cargo Mayor+) | `Store.save_contact('Cliente')` | `call: save_contact` | `test_core.py` |
| Crear proveedor | `catalog` (Cargo Mayor+) | `Store.save_contact('Proveedor')` | `call: save_contact` | `test_core.py` |
| Editar contacto | `catalog` (Cargo Mayor+) | `Store.save_contact()` con `cid` | `call: save_contact` | `test_core.py` |
| Activar/Desactivar contacto | `catalog` (Cargo Mayor+) | `Store.save_contact(active=0/1)` | `call: save_contact` | `test_core.py` |
| Asociar proveedor a recurso | `catalog` (Cargo Mayor+) | `Store.set_supplier()` | `call: set_supplier` | `test_core.py` |
---

## 5. Recursos (Catálogo de costos)

| Funcionalidad | Permiso | Método Store | Endpoint API | Prueba |
|---------------|---------|--------------|--------------|--------|
| Listar recursos | `business` | `Store.resources(search, category)` | `call: resources` | `test_core.py` |
---

## 7. APU (Análisis de Precios Unitarios) — Núcleo crítico

| Funcionalidad | Permiso | Método Store | Endpoint API | Prueba |
|---------------|---------|--------------|--------------|--------|
| Listar APU catálogo | `business` | `AcademicFeatures.apus()` | `call: apus` | `test_academic_features.py` |
| Crear APU | `catalog` (Cargo Mayor+) | `AcademicFeatures.save_apu()` | `call: save_apu` | `test_academic_features.py` |
| Editar APU | `catalog` (Cargo Mayor+) | `AcademicFeatures.save_apu(aid=...)` | `call: save_apu` | `test_academic_features.py` |
| Activar/Desactivar APU | `catalog` (Cargo Mayor+) | `AcademicFeatures.save_apu(active=0/1)` | `call: save_apu` | `test_academic_features.py` |
| Ver composición APU (breakdown) | `business` | `AcademicFeatures.apu_breakdown(aid)` | `call: apu_breakdown` | `test_academic_features.py` |
| Costo unitario APU (template) | `business` | `AcademicFeatures.apu_template_cost(aid)` | `call: apu_template_cost` | `test_core.py::test_independent_calculation` |
| Agregar recurso a APU | `catalog` (Cargo Mayor+) | `AcademicFeatures.set_apu_component()` | `call: set_apu_component` | `test_academic_features.py` |
| Editar consumo recurso en APU | `catalog` (Cargo Mayor+) | `AcademicFeatures.set_apu_component()` | `call: set_apu_component` | `test_academic_features.py` |
| Quitar recurso de APU | `catalog` (Cargo Mayor+) | `AcademicFeatures.remove_apu_component()` | `call: remove_apu_component` | `test_academic_features.py` |
| Asociar APU a partida | `catalog` (Cargo Mayor+) | `AcademicFeatures.link_apu(iid, aid, factor)` | `call: link_apu` | `test_academic_features.py` |
| Ajustar factor asociación | `catalog` (Cargo Mayor+) | `AcademicFeatures.link_apu()` (upsert) | `call: link_apu` | `test_academic_features.py` |
| Desasociar APU de partida | `catalog` (Cargo Mayor+) | `AcademicFeatures.unlink_apu()` | `call: unlink_apu` | `test_academic_features.py` |
| Ver partidas que usan un APU | `business` | `AcademicFeatures.apu_items(aid)` | `call: apu_items` | `test_academic_features.py` |
| Costo unitario partida (con factores) | `business` | `Store.apu_cost(iid)` | `call: apu_cost` | `test_core.py::test_independent_calculation` |
| Breakdown partida (todos APU × factor) | `business` | `Store.breakdown(iid)` | `call: breakdown` | `test_core.py` |
| Advertencia APU compartido (edición) | `catalog` | UI check: `apu_items(aid).length > 1` | (cliente) | `test_desktop_redesign.py` |

**Reglas de negocio críticas (comprobadas en tests):**
- Un APU puede asociarse a múltiples partidas con factores distintos.
- El costo unitario de la partida = Σ(APU_cost × factor) por cada APU asociado.
- Cambiar precio de recurso **no afecta** presupuestos emitidos (snapshot en `issued_totals`).
- Unidad del APU debe coincidir con unidad de la partida al asociar.
- Recurso inactivo → no se puede agregar a APU.
- APU inactivo o sin recursos → no se puede agregar partida a presupuesto.

---

## 8. Presupuestos

| Funcionalidad | Permiso | Método Store | Endpoint API | Prueba |
|---------------|---------|--------------|--------------|--------|
| Listar resúmenes presupuesto | `business` | `Store.budget_summaries()` | `call: budget_summaries` | `test_core.py` |
| Ver detalle presupuesto | `business` | `Store.budget(bid)` + `Store.lines(bid)` | `call: budget` + `call: lines` | `test_core.py` |
| Crear presupuesto (borrador) | `business` | `Store.save_budget()` | `call: save_budget` | `test_core.py` |
| Editar datos presupuesto | `business` | `Store.save_budget(bid=...)` | `call: save_budget` | `test_core.py` |
| Agregar/Actualizar línea | `business` | `Store.add_line(bid, iid, qty)` | `call: add_line` | `test_core.py` |
| Quitar línea | `business` | `Store.remove_line(bid, lid)` | `call: remove_line` | `test_core.py` |
| Emitir presupuesto | `business` | `Store.issue(bid)` | `call: issue` | `test_core.py::test_issued_snapshot_survives_master_changes` |
| Generar PDF cliente | `business` | `Store.document_bytes(bid)` + `build_pdf()` | `call: document_bytes` | `test_api.py::test_pdf_generated_server_side_and_conserved` |
| Registrar envío a cliente | `business` | `Store.mark_sent(bid)` | `call: mark_sent` | `test_core.py` |
| Ver PDF emitido (recuperar) | `business` | `Store.document_bytes(bid)` | `call: document_bytes` | `test_api.py::test_pdf_generated_server_side_and_conserved` |
| **Inmutabilidad emitido** | — | Triggers BD + `Store.editable()` | `call: save_budget` (422), `call: add_line` (422) | `test_core.py::test_issued_edit_and_sql_write_blocked` |

---

## 9. Proyectos (Seguimiento financiero)

| Funcionalidad | Permiso | Método Store | Endpoint API | Prueba |
|---------------|---------|--------------|--------------|--------|
| Listar proyectos | `business` | `Store.projects()` | `call: projects` | `test_project_costs.py` |
| Ver control costos proyecto | `business` | `Store.cost_summary(pid)` | `call: cost_summary` | `test_project_costs.py` |
| Avanzar estado proyecto | `business` | `Store.advance_project(pid, new_state)` | `call: advance_project` | `test_project_costs.py` |
| Definir presupuesto interno (allocations) | `catalog` (Cargo Mayor+) | `Store.set_allocations(pid, values)` | `call: set_allocations` | `test_project_costs.py` |
| Registrar gasto real | `business` | `Store.add_expense()` | `call: add_expense` | `test_project_costs.py` |
| Anular gasto (conserva historial) | `business` | `Store.void_expense()` | `call: void_expense` | `test_project_costs.py` |
| Registrar compromiso | `business` | `AcademicFeatures.add_commitment()` | `call: add_commitment` | `test_academic_features.py` |
| Cerrar compromiso | `business` | `AcademicFeatures.close_commitment()` | `call: close_commitment` | `test_academic_features.py` |
| Ver historial compromisos | `business` | `AcademicFeatures.commitments(pid)` | `call: commitments` | `test_academic_features.py` |

**Estados proyecto (flujo obligatorio):**
1. `Enviado a cliente` (creado por `mark_sent`)
2. `Proyecto Aprobado` → **permite gastos y compromisos**
3. `Proyecto en Ejecución`
4. `Proyecto Finalizado` (solo lectura)

**Cálculos (fuente autoritativa = backend):**
- `Destinado` = Σ(lineas presupuesto emitido × qty) por categoría (snapshot APU) **OR** allocations manuales si existen.
- `Gasto real` = Σ(expenses no anulados) por categoría.
- `Compromiso` = Σ(commitments abiertos - pagados) por categoría.
- `Saldo` = Destinado - Gasto real.
- `Disponible` = Saldo - Compromiso.
- **Negativo permitido** (sobrecostos).

---

## 10. Reportes (5 originales — no inventar)

| Reporte | Permiso | Método Store | Endpoint API | Filtros | Exportación |
|---------|---------|--------------|--------------|---------|-------------|
| Listado de recursos | `business` | `Store.resources()` | `call: resources` | búsqueda, categoría | CSV |
| Listado de partidas | `business` | `Store.items()` + `apu_cost` | `call: items` + `call: apu_cost` | — | CSV |
| Detalle de APU | `business` | `Store.breakdown()` por partida | `call: breakdown` | — | CSV |
| Presupuesto detallado | `business` | `Store.lines(bid)` + totales | `call: lines` + `call: total` | selector presupuesto | CSV |
| Resumen de presupuestos | `business` | `Store.budget_summaries()` | `call: budget_summaries` | — | CSV |

**Regla:** Exportación CSV debe corresponder exactamente a filas mostradas con filtros aplicados.

---
---

## 12. Sistema y Utilidades

| Funcionalidad | Permiso | Método Store | Endpoint API | Prueba |
|---------------|---------|--------------|--------------|--------|
| Ver revisión actual (optimistic lock) | `business` | `Store.revision` (propiedad) | `call: revision` | `test_api.py::test_stale_write_rejected_without_overwrite` |
| Concurrencia: escritura con `If-Match` | `business` | `RemoteStore` envía header | `POST /v1/call` + `If-Match` | `test_api.py::test_stale_write_rejected_without_overwrite` |
| Validación RUT chileno | — | `business_rules.rut()` | (cliente + servidor) | `test_core.py` |
| Formato moneda CLP (es-CL) | — | `business_rules.MONEY.format()` | (cliente + servidor) | `test_core.py` |
| Precisión Decimal (ROUND_HALF_UP) | — | `business_rules.MONEY.round()` | (cliente + servidor) | `test_core.py::test_precision_and_half_up` |

---

## 13. Funcionalidades NO implementadas (fuera de alcance RC5)

| Funcionalidad | Estado | Nota |
|---------------|--------|------|
| Recuperación contraseña (email) | ❌ Pendiente | Requiere servicio SMTP; procedimiento admin documentado |
| Baja permanente cuentas | ❌ Pendiente | Análisis integridad referencial + auditoría |
| Inventario compras / stock | ❌ Fuera alcance | No solicitado |
| Rentabilidad / márgenes | ❌ Fuera alcance | No solicitado |
| Seguimiento físico obra | ❌ Fuera alcance | No solicitado |
| Registro público usuarios | ❌ No aplica | Cuentas solo admin |
| 2FA / MFA | ❌ No implementado | Futuro |

---

## 14. Pruebas existentes (RC5) — Resumen

| Archivo | Cobertura | Estado RC5 |
|---------|-----------|------------|
| `test_core.py` | Dominio, precisión, inmutabilidad, backup, login | ✅ 124 regresión |
| `test_api.py` | Auth, permisos, concurrencia, PDF server-side, wire | ✅ |
| `test_maria_store.py` | Migración, inmutabilidad, backup, API sobre MariaDB | ⚠️ Requiere `SEFEL_MARIA_TEST_CONFIG` |
| `test_academic_features.py` | APU catálogo, componentes, link/unlink, factores | ✅ |
| `test_project_costs.py` | Proyectos, gastos, compromisos, allocations | ✅ |
| `test_roles.py` | Perfiles, permisos, bloqueos | ✅ |
| `test_security_pentest.py` | Inyección, límites, headers, validaciones | ✅ |
| `test_desktop_redesign.py` | UI: login, APU, presupuestos, navegación, permisos | ✅ |
| `test_ui_navigation.py` | Flujos navegación, formularios | ✅ |
| `test_remote_store.py` | Proxy remoto, health, conexión | ✅ |
| `test_workflows.py` | Flujos completos E2E | ✅ |

---

## Próximos pasos (Fase 1)
1. Validar esta matriz contra código real (ya hecho en auditoría).
2. Generar `API-CONTRACT.md` con esquemas request/response exactos.
3. Documentar esquema BD MariaDB completo (DDL desde `maria_store.py` + `protection_triggers`).
4. Definir tipos TypeScript correspondientes (`src/types/api.ts`).

## 11. Respaldos y Mantenimiento

| Funcionalidad | Permiso | Método Store | Endpoint API | Prueba |
|---------------|---------|--------------|--------------|--------|
| Respaldar negocio (SQLite local) | `backup` (Cargo Mayor+) | `Store.backup(path)` | `call: backup` (bytes SQLite) | `test_core.py::test_backup_reopens` |
| Respaldar central (MariaDB → SQLite) | `backup` (Cargo Mayor+) | `MariaStore._export_snapshot()` | `call: backup` | `test_maria_store.py::test_migration_workflow_backup_and_immutability` |
| Respaldo programado servidor | — | `server_backup.backup()` | (interno, cron) | `test_maria_store.py` |
| Migración SQLite → MariaDB | — | `migrate_to_maria.migrate()` | (offline, CLI) | `test_maria_store.py` |
| Provisión BD runtime (usuario limitado) | — | `provision_maria.provision()` | (offline, CLI) | `test_maria_store.py` |
| Cargar datos DEMO | `catalog` (Cargo Mayor+) | `Store.seed_demo()` / `populate()` | `call: load_demo` | `test_core.py`, `test_api.py` |
**Reglas críticas (comprobadas):**
- Presupuesto emitido: código, fecha, proyecto, cliente, líneas, precios, totales, PDF **inmutables**.
- `issued_totals` congela subtotal de cada línea al emitir.
- Triggers BD previenen UPDATE/DELETE/INSERT en `budgets`/`budget_lines`/`issued_totals`/`customer_documents` si status=`Emitido`.
- PDF se genera **solo en servidor** (`document_bytes` rechaza `content` externo → 403).
- Cliente obligatorio al emitir (snapshot en `client_snapshot`).
- Emisión duplica: `mark_sent` crea proyecto en estado `Enviado a cliente`.
| Buscar recursos (texto, categoría) | `business` | `Store.resources(search, category)` | `call: resources` | `test_core.py` |
| Crear recurso | `catalog` (Cargo Mayor+) | `Store.save_resource()` | `call: save_resource` | `test_core.py::test_invalid_numbers_and_required` |
| Editar recurso | `catalog` (Cargo Mayor+) | `Store.save_resource(rid=...)` | `call: save_resource` | `test_core.py` |
| Activar/Desactivar recurso | `catalog` (Cargo Mayor+) | `Store.save_resource(active=0/1)` | `call: save_resource` | `test_core.py::test_inactive_resource_cannot_be_added` |
| Código automático (REC-XXXXXX) | `catalog` | `AcademicFeatures.validated_code()` | (interno) | `test_core.py` |
| Validar precio (Decimal, 4 dec max) | `catalog` | `core.amount()` | (interno) | `test_core.py::test_precision_and_half_up` |
| Guía referencial Sodimac | `catalog` | `sodimac_reference.refresh()` | (local, no API) | `test_demo_reference.py` |

**Categorías válidas:** `Material`, `Mano de obra`, `Equipo`, `Herramienta`

---

## 6. Partidas (Items)

| Funcionalidad | Permiso | Método Store | Endpoint API | Prueba |
|---------------|---------|--------------|--------------|--------|
| Listar partidas | `business` | `Store.items()` | `call: items` | `test_core.py` |
| Crear partida | `catalog` (Cargo Mayor+) | `Store.save_item()` | `call: save_item` | `test_core.py` |
| Editar partida | `catalog` (Cargo Mayor+) | `Store.save_item(iid=...)` | `call: save_item` | `test_core.py` |
| Activar/Desactivar partida | `catalog` (Cargo Mayor+) | `Store.save_item(active=0/1)` | `call: save_item` | `test_core.py::test_inactive_item_cannot_be_added` |
| Cambiar unidad (si sin APU) | `catalog` | `Store.save_item()` (valida) | `call: save_item` | `test_core.py` |
| Código automático (PAR-XXXXXX) | `catalog` | `AcademicFeatures.validated_code()` | (interno) | `test_core.py` |
## Identidad de trabajadores

| Requisito | Implementación | Evidencia |
| --- | --- | --- |
| Propietario único | installation_owner, initialize_owner.py y rol efectivo | test_workers.py |
| Autorización previa y RUT único | worker_enrollment, authorize_worker y normalización módulo 11 | test_workers.py |
| Registro con invitación y aprobación | POST /v1/register, review_worker y WorkersPanel | test_workers.py y recorrido WebView2 |
| Sesiones y recuperación | auth_epoch, recover_owner.py y restricción de rol técnico | test_workers.py |
| Lectura de estados del teclado | keyboard_locks en Rust y eventos de WebView2 | Evidencia de estado en captura, cambios físicos pendientes |
