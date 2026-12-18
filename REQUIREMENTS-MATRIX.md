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

## 13. Estado histórico RC5 y cambios posteriores

| Funcionalidad | Estado | Nota |
|---------------|--------|------|
| Recuperación contraseña (email) | ❌ Pendiente | Requiere servicio SMTP; procedimiento admin documentado |
| Baja permanente cuentas | ❌ Pendiente | Análisis integridad referencial + auditoría |
| Inventario compras / stock | ❌ Fuera alcance | No solicitado |
| Rentabilidad / márgenes | ❌ Fuera alcance | No solicitado |
| Seguimiento físico obra | Pendiente de homologación | API, migración 015 y cliente integrados; véase requisito 34 |
| Solicitudes abiertas de registro | Verificado mediante pruebas | Requieren aprobación administrativa; véase requisito 01 |
| Segundo factor administrativo | Implementado; pendiente de homologación comercial | TOTP y recuperación en backend y cliente; `backend/src/test_admin_totp.py` |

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
| Respaldo programado servidor | — | `server_backup.backup()` | (interno, cron) | `test_maria_store.py`, `test_backup_completeness.py` (MariaDB aislada, escritura concurrente y restauración) |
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

## Decisiones de la especificación maestra

Cotejo inicial del 3 de diciembre de 2026 sobre main `1a11d49`. La línea remite a ESPECIFICACION-MAESTRA.md. La evidencia de grupo identifica dónde verificar el requisito, sin acreditar subcriterios por sí sola. Los estados verificados usan pruebas existentes del bloque y requieren revisar cobertura antes de declarar aceptación.

| Requisito | Decisión | Estado | Línea | Código o evidencia inicial |
|---|---|---|---:|---|
| 01 | Solicitudes de registro | Verificado mediante pruebas | 389 | `backend/src/test_workers.py`, `backend/src/test_admin_totp.py`, `desktop/src/pages/RegistrationForm.test.tsx` |
| 02 | Recuperación de contraseña | Pendiente de homologación | 433 | `backend/src/test_password_recovery.py` verifica emisión, canje y revocación en MariaDB aislada; interfaz comprobada con API sintética. Con 013, el respaldo programado probado en `ce8c84e` restauró la tabla vacía, conservó su clave foránea y permitió emitir un código nuevo. A homologa el flujo comercial. [Ensayo de respaldo y restauración](https://github.com/bastiiiuuu/SEFEL/issues/159#issuecomment-7831196834). |
| 03 | Roles | Verificado mediante pruebas | 441 | `backend/src/test_workers.py`, `backend/src/test_admin_totp.py`, `desktop/src/pages/RegistrationForm.test.tsx` |
| 04 | Proyectos asignados | Verificado mediante pruebas | 461 | `backend/src/test_project_costs.py`, `backend/src/test_budget_concurrency.py`, `backend/src/test_workflows.py` |
| 05 | Auditoría | Implementado | 493 | `backend/src/core.py` (auditoría) y `desktop/src/pages/AdminPage.tsx` |
| 06 | Catálogo inicial | Implementado parcialmente | 517 | `backend/src/core.py`, `backend/src/sodimac_reference.py`, `backend/src/assets/sodimac-referencia.json` |
| 07 | Historial de precios | Pendiente de homologación | 523 | Historial, registro controlado y evaluación de impacto integrados, verificados por RPC con MariaDB y en WebView2 aislado. [#152](https://github.com/bastiiiuuu/SEFEL/pull/152) incorporó la comparación manual y el historial de aplicación de ofertas. A homologa el cliente. La consulta en vivo de la fuente se acuerda en [#54](https://github.com/bastiiiuuu/SEFEL/issues/54). |
| 08 | Eliminación | Implementado parcialmente | 543 | [#196](https://github.com/bastiiiuuu/SEFEL/pull/196) integra eliminación o desactivación de recursos, APU y partidas según sus dependencias, con protección conservadora de referencias históricas. `backend/src/test_catalog_deletion.py` y `backend/src/test_catalog_deletion_race.py` cubren integridad y concurrencia. Falta homologar en el cliente nativo y revisar los demás tipos de registro. |
| 09 | Importación masiva | Pendiente de homologación | 551 | Plantillas, vista previa y confirmación de Recursos, APU y Partidas integradas en [PR #145](https://github.com/bastiiiuuu/SEFEL/pull/145). FastAPI y MariaDB aislada verifican bloqueo atómico, huella y revisión en `backend/src/test_api.py` y `backend/src/test_catalog_import.py`. PROGRESS.md conserva la prueba nativa con API sintética. La homologación con backend real y el límite del proxy siguen en [#98](https://github.com/bastiiiuuu/SEFEL/issues/98). |
| 10 | Comparación de proveedores | Pendiente de homologación | 577 | [#152](https://github.com/bastiiiuuu/SEFEL/pull/152) integró el RPC y el cliente de ofertas manuales, la selección autorizada y el historial del precio aplicado. `backend/src/test_supplier_pricing.py` verifica en MariaDB la comparación por unidad, moneda y base y la conservación de los presupuestos emitidos. A homologa el flujo manual. |
| 11 | APU reutilizables | Verificado mediante pruebas | 585 | `backend/src/test_academic_features.py`, `backend/src/test_budget_concurrency.py`, `desktop/tests/regression/audit.cjs` |
| 12 | Fuentes externas | Implementado parcialmente | 593 | `backend/src/sodimac_reference.py` normaliza referencias de fuentes controladas. La API permite registrar y evaluar una referencia de forma explícita. La selección autorizada del precio usa un flujo separado y conserva los documentos emitidos. La consulta en vivo a Sodimac requiere acordar la fuente y el contrato en [#54](https://github.com/bastiiiuuu/SEFEL/issues/54). |
| 13 | Permisos del catálogo | Verificado mediante pruebas | 605 | `backend/src/test_academic_features.py`, `backend/src/test_budget_concurrency.py`, `desktop/tests/regression/audit.cjs` |
| 14 | Composición económica | Implementado parcialmente | 631 | `backend/src/core.py`, `backend/src/business_rules.py`, `backend/src/documents.py`, `backend/src/test_workflows.py`, `backend/src/test_maria_unit_price.py` |
| 15 | Porcentajes | Implementado parcialmente | 655 | `backend/src/core.py`, `backend/src/business_rules.py`, `backend/src/documents.py`, `backend/src/test_workflows.py` |
| 16 | Estados | Verificado mediante pruebas | 663 | `backend/src/test_project_costs.py`, `backend/src/test_budget_concurrency.py`, `backend/src/test_workflows.py` |
| 17 | Duplicación | Pendiente de homologación | 685 | RPC y cliente integrados; `backend/src/test_budget_concurrency.py` y `desktop/src/pages/DuplicateBudgetDialog.test.tsx` comprueban unidades, precios, preservación del original y manejo de respuestas inciertas. Dos solicitudes simultáneas con la misma revisión global crearon un solo borrador y conservaron el PDF en MariaDB. A homologa en dos equipos. [Ensayo en #127](https://github.com/bastiiiuuu/SEFEL/issues/127#issuecomment-7828963233). |
| 18 | Revisiones | Implementado parcialmente | 693 | Dominio, RPC y cliente integrados en PR #154; `backend/src/test_budget_revisions.py` y pruebas H09 verifican historial y concurrencia en entornos aislados. El vínculo adicional muestra una revisión dentro de la misma obra y conserva la base de cálculo. Faltan acordar la sustitución de la base y homologar el flujo comercial en [#51](https://github.com/bastiiiuuu/SEFEL/issues/51). |
| 19 | Vigencia | Implementado parcialmente | 699 | Plazos, consulta, PDF y restauración probados en `backend/src/test_quote_validity.py` y `backend/src/test_migration_issued_integrity.py`. Los PR #164 y #165 integraron las lecturas HTTP y la interfaz verificada en WebView2 con MariaDB aislada. La emisión ordinaria deja el período sin registrar. La fecha inicial de la emisión con vigencia, el cambio de plazo, los efectos del vencimiento y la homologación siguen en [#55](https://github.com/bastiiiuuu/SEFEL/issues/55#issuecomment-7829227101). |
| 20 | PDF | Implementado parcialmente | 707 | `backend/src/core.py`, `backend/src/business_rules.py`, `backend/src/documents.py`, `backend/src/test_workflows.py`, `backend/src/test_migration_issued_integrity.py` |
| 21 | Identidad documental | Implementado parcialmente | 721 | `backend/src/core.py`, `backend/src/business_rules.py`, `backend/src/documents.py`, `backend/src/test_workflows.py` |
| 22 | Exportaciones | Verificado mediante pruebas | 749 | `backend/src/test_academic_features.py`, `backend/src/test_budget_concurrency.py`, `desktop/tests/regression/audit.cjs` |
| 23 | Emisión | Verificado mediante pruebas | 761 | `backend/src/test_project_costs.py`, `backend/src/test_budget_concurrency.py`, `backend/src/test_workflows.py` |
| 24 | Conversión en proyecto | Verificado mediante pruebas | 767 | `backend/src/test_project_costs.py`, `backend/src/test_budget_concurrency.py`, `backend/src/test_workflows.py` |
| 25 | Eliminación | Implementado parcialmente | 777 | [#198](https://github.com/bastiiiuuu/SEFEL/pull/198) integra eliminación auditada de borradores sin dependencias, confirmación y protección de emitidos; `backend/src/test_budget_deletion.py`, `backend/src/test_budget_deletion_race.py` y `desktop/src/components/ui/DeleteDraftBudgetButton.test.tsx` cubren el flujo. Falta anulación autorizada y auditada de emitidos y homologación nativa. |
| 26 | Asignación de proyectos | Implementado parcialmente | 787 | `backend/src/workers.py`, `backend/tools/`, `desktop/src/pages/AdminPage.tsx` |
| 27 | Estados de proyectos | Verificado mediante pruebas | 793 | `backend/src/test_project_costs.py`, `backend/src/test_budget_concurrency.py`, `backend/src/test_workflows.py` |
| 28 | Gastos | Pendiente de homologación | 807 | `backend/src/test_expense_reviews.py`, `backend/src/test_api.py` y regresión Playwright acreditan revisión, permisos y exclusión del costo real. PR #144 integrado; faltan homologación nativa y despliegue compatible. |
| 29 | Comprobantes | Implementado parcialmente | 817 | Persistencia por gasto, permisos, huellas y restauración en `backend/src/test_receipts.py`. HTTP y cliente integrados en [#150](https://github.com/bastiiiuuu/SEFEL/pull/150). Pendiente homologación nativa con backend real y verificación del proxy en [#57](https://github.com/bastiiiuuu/SEFEL/issues/57). |
| 30 | Compromisos | Verificado mediante pruebas | 833 | `backend/src/test_project_costs.py`, `backend/src/test_budget_concurrency.py`, `backend/src/test_workflows.py` |
| 31 | Distribución presupuestaria | Implementado parcialmente | 849 | `desktop/src/pages/ProjectsPage.tsx`, `backend/src/core.py`, `backend/src/academic_features.py` |
| 32 | Alertas financieras | Implementado parcialmente | 857 | `desktop/src/pages/ProjectsPage.tsx`, `backend/src/core.py`, `backend/src/academic_features.py` |
| 33 | Sobrecostos | Verificado mediante pruebas | 871 | `backend/src/test_project_costs.py`, `backend/src/test_budget_concurrency.py`, `backend/src/test_workflows.py` |
| 34 | Avance físico | Pendiente de homologación | 881 | PR #158 integrado: API, migración 015 y cliente comprobados en MariaDB aislada y WebView2. Pendientes validación de ponderación, recuperación comercial y homologación antes del despliegue. |
| 35 | Bitácora | Pendiente de homologación | 891 | RPC y cliente integrados en [#151](https://github.com/bastiiiuuu/SEFEL/pull/151). `backend/src/test_project_log.py` verifica alcance, autor, historial y restauración. FastAPI con MariaDB conservó la paginación al agregar una entrada y rechazó el cursor tras retirar la asignación. A homologa el cliente. [Ensayo en #53](https://github.com/bastiiiuuu/SEFEL/issues/53#issuecomment-7829074428). |
| 36 | Información de Jefe de Terreno | Implementado parcialmente | 903 | `desktop/src/pages/ProjectsPage.tsx`, `backend/src/core.py`, `backend/src/academic_features.py` |
| 37 | Cierre de proyectos | Implementado parcialmente | 921 | `desktop/src/pages/ProjectsPage.tsx`, `backend/src/core.py`, `backend/src/academic_features.py` |
| 38 | Reportes financieros | Implementado parcialmente | 929 | `desktop/src/pages/ProjectsPage.tsx`, `backend/src/core.py`, `backend/src/academic_features.py` |
| 39 | Diseño | Implementado parcialmente | 945 | `desktop/src/pages/DashboardPage.tsx`, `desktop/src/pages/SettingsPage.tsx`, `desktop/src/index.css` |
| 40 | Temas | Verificado mediante pruebas | 953 | `desktop/tests/regression/audit.cjs`, `desktop/src/layouts/Layout.tsx`, `desktop/src/theme/motion.ts` |
| 41 | Menú lateral | Verificado mediante pruebas | 963 | `desktop/tests/regression/audit.cjs`, `desktop/src/layouts/Layout.tsx`, `desktop/src/theme/motion.ts` |
| 42 | Dashboard por rol | Implementado parcialmente | 981 | `desktop/src/pages/DashboardPage.tsx`, `desktop/src/pages/SettingsPage.tsx`, `desktop/src/index.css` |
| 43 | Notificaciones | Implementado | 1041 | `desktop/src/main.tsx`, `desktop/src/stores/themeStore.ts`, `desktop/src/components/ui/GlassToast.tsx` |
| 44 | Buscador global | Pendiente de homologación | 1063 | PR #160 integrado: API autorizada, Ctrl+K, pruebas de frontend y backend y recorrido WebView2 con MariaDB aislada. Pendiente homologación comercial y corrección local del reparto de resultados. |
| 45 | Actualización central | Implementado | 1083 | `desktop/src/main.tsx`, `desktop/src/stores/themeStore.ts`, `desktop/src/components/ui/GlassToast.tsx` |
| 46 | Formularios | Implementado parcialmente | 1099 | `desktop/src/pages/DashboardPage.tsx`, `desktop/src/pages/SettingsPage.tsx`, `desktop/src/index.css` |
| 47 | Tablas | Implementado parcialmente | 1111 | `desktop/src/pages/DashboardPage.tsx`, `desktop/src/pages/SettingsPage.tsx`, `desktop/src/index.css` |
| 48 | Preferencias | Implementado | 1133 | `desktop/src/main.tsx`, `desktop/src/stores/themeStore.ts`, `desktop/src/components/ui/GlassToast.tsx` |
| 49 | Localización | Implementado parcialmente | 1149 | `desktop/src/pages/DashboardPage.tsx`, `desktop/src/pages/SettingsPage.tsx`, `desktop/src/index.css` |
| 50 | Atajos | Implementado parcialmente | 1165 | `desktop/src/pages/DashboardPage.tsx`, `desktop/src/pages/SettingsPage.tsx`, `desktop/src/index.css` |
| 51 | Ayuda | No implementado | 1171 | Sin flujo integral en `backend/src/api_server.py` y las páginas de `desktop/src/pages/` del ámbito |
| 52 | Desconexión | Pendiente de homologación | 1181 | `PUESTA-EN-MARCHA.md`, `desktop/src/services/api.ts`, protocolo A-006 en PUESTA-EN-MARCHA.md; ejecución en segundo equipo pendiente |
| 53 | Accesibilidad | Implementado parcialmente | 1193 | `desktop/src/pages/DashboardPage.tsx`, `desktop/src/pages/SettingsPage.tsx`, `desktop/src/index.css` |
| 54 | Identidad empresarial | Implementado parcialmente | 1209 | `desktop/src/pages/DashboardPage.tsx`, `desktop/src/pages/SettingsPage.tsx`, `desktop/src/index.css` |
| 55 | Distribución | Pendiente de homologación | 1229 | `desktop/tools/build-production.ps1`, `desktop/src-tauri/tauri.conf.json`, releases comercial y de homologación |
| 56 | Actualizaciones | No implementado | 1245 | Sin flujo integral en `backend/src/api_server.py` y las páginas de `desktop/src/pages/` del ámbito |
| 57 | Actualizaciones obligatorias | No implementado | 1255 | Sin flujo integral en `backend/src/api_server.py` y las páginas de `desktop/src/pages/` del ámbito |
| 58 | Instalador | Pendiente de homologación | 1267 | `desktop/tools/build-production.ps1`, `desktop/src-tauri/tauri.conf.json`, releases comercial y de homologación |
| 59 | Compatibilidad | Pendiente de homologación | 1273 | `desktop/tools/build-production.ps1`, `desktop/src-tauri/tauri.conf.json`, releases comercial y de homologación |
| 60 | Entornos | Pendiente de homologación | 1279 | Configuraciones de build y staging separadas, generador aislado y comprobaciones CI de ambos perfiles |
| 61 | Información de versión | Implementado parcialmente | 1289 | `desktop/src/pages/DashboardPage.tsx`, `desktop/src/pages/SettingsPage.tsx`, `desktop/src/index.css` |
| 62 | Servidor central | Pendiente de homologación | 1305 | `PUESTA-EN-MARCHA.md`, `desktop/src/services/api.ts`, protocolo A-006 en PUESTA-EN-MARCHA.md; ejecución en segundo equipo pendiente |
| 63 | Inicio de sesión | Verificado mediante pruebas | 1311 | `backend/src/test_workers.py`, `backend/src/test_admin_totp.py`, `desktop/src/pages/RegistrationForm.test.tsx` |
| 64 | GitHub Releases | Pendiente de homologación | 1319 | `desktop/tools/build-production.ps1`, `desktop/src-tauri/tauri.conf.json`, releases comercial y de homologación |
| 65 | Diagnóstico | Implementado parcialmente | 1329 | `desktop/src/pages/DashboardPage.tsx`, `desktop/src/pages/SettingsPage.tsx`, `desktop/src/index.css` |
| 66 | Desinstalación | Pendiente de homologación | 1345 | `desktop/tools/build-production.ps1`, `desktop/src-tauri/tauri.conf.json`, releases comercial y de homologación |
| 67 | Autenticación de dos factores | Verificado mediante pruebas | 1355 | `backend/src/test_workers.py`, `backend/src/test_admin_totp.py`, `desktop/src/pages/RegistrationForm.test.tsx` |
| 68 | Inactividad | Implementado parcialmente | 1375 | `backend/src/api_server.py`, `backend/src/admin_totp.py`, `backend/src/test_api.py` |
| 69 | Sesiones simultáneas | Implementado parcialmente | 1383 | `backend/src/api_server.py`, `backend/src/admin_totp.py`, `backend/src/test_api.py` |
| 70 | Administración de sesiones | Verificado mediante pruebas | 1389 | `backend/src/test_workers.py`, `backend/src/test_admin_totp.py`, `backend/src/test_recovery_session_revocation.py`, `desktop/src/pages/RegistrationForm.test.tsx` |
| 71 | Restablecimiento | Implementado parcialmente | 1403 | `backend/tools/recover_owner.py` y `backend/src/test_workers.py` cubren recuperación privada del propietario y revocación. `backend/src/test_admin_totp.py` prueba códigos de segundo factor. El canje temporal se integró en [#148](https://github.com/bastiiiuuu/SEFEL/pull/148). `backend/src/test_password_recovery.py` acredita emisión, canje único, revocación y restauración con migración 013 reaplicada. Pendiente homologación del cliente nativo con MariaDB real. |
| 72 | Respaldos | Implementado parcialmente | 1413 | `backend/src/server_backup.py`, `RESTORE-RUNBOOK.md`; A-002: tarea nativa comercial instalada y primera ejecución verificada el 14-12-2026. Pendientes monitoreo, retención, copia externa y homologación |
| 73 | Retención | Implementado parcialmente | 1423 | `backend/src/server_backup.py`, `RESTORE-RUNBOOK.md`, `PUESTA-EN-MARCHA.md` |
| 74 | Destino externo | Implementado parcialmente | 1429 | `backend/src/server_backup.py`, `RESTORE-RUNBOOK.md`, `PUESTA-EN-MARCHA.md` |
| 75 | Panel de infraestructura | Implementado parcialmente | 1439 | Último respaldo y disponibilidad de la API en `backend/src/test_monitoring.py`. El candidato del PR #170 reconoce marcas de volcados MariaDB y conserva autorización de la API; probado con MariaDB aislada. Una marca no verifica integridad ni restauración. Pendiente CI y homologación integral del panel, almacenamiento y certificado HTTPS. |
| 76 | Auditoría | Implementado | 1459 | `backend/src/core.py` (auditoría) y `desktop/src/pages/AdminPage.tsx` |
| 77 | Adjuntos | Implementado parcialmente | 1467 | Documentos privados por obra integrados en [#150](https://github.com/bastiiiuuu/SEFEL/pull/150). En `backend/src/test_receipts.py` se verifica carga cercana al límite, descarga íntegra y revocación con MariaDB aislada. Pendiente homologación nativa con backend real y verificación del proxy en [#57](https://github.com/bastiiiuuu/SEFEL/issues/57). |
| 78 | Mantenimiento | Implementado parcialmente | 1479 | `backend/src/server_backup.py`, `RESTORE-RUNBOOK.md`, `PUESTA-EN-MARCHA.md` |
| 79 | Alertas de seguridad | Implementado parcialmente | 1493 | `backend/src/api_server.py`, `backend/src/admin_totp.py`, `backend/src/test_api.py` |
| 80 | Descarga de respaldos | Implementado parcialmente | 1501 | `backend/src/server_backup.py`, `RESTORE-RUNBOOK.md`, `PUESTA-EN-MARCHA.md` |
| 81 | Recuperación | Implementado parcialmente | 1509 | `backend/src/test_maria_store.py`, `backend/tools/check_native_restore.py`, `RESTORE-RUNBOOK.md`; copia comercial del 14-12 restaurada aisladamente con diez disparadores e integridad de filas. Sin PDF históricos presentes; pendientes autenticación y recuperación documental |
| 82 | Revisión de seguridad | Implementado parcialmente | 1515 | `backend/src/api_server.py`, `backend/src/admin_totp.py`, `backend/src/test_api.py` |
| 83 | Comentarios | Implementado parcialmente | 1531 | `backend/README.md`, `desktop/README.md`, `backend/docs/ARQUITECTURA.md`, `PROGRESS.md` |
| 84 | Manual del programador | Implementado parcialmente | 1553 | `backend/README.md`, `desktop/README.md`, `backend/docs/ARQUITECTURA.md`, `PROGRESS.md` |
| 85 | Manual de usuario | Implementado parcialmente | 1559 | `backend/README.md`, `desktop/README.md`, `backend/docs/ARQUITECTURA.md`, `PROGRESS.md` |
| 86 | Diagramas | Implementado parcialmente | 1563 | `backend/README.md`, `desktop/README.md`, `backend/docs/ARQUITECTURA.md`, `PROGRESS.md` |
| 87 | Plan de pruebas | Implementado parcialmente | 1581 | `backend/src/test_maria_store.py`, `backend/docs/PRUEBAS.md`, `RESTORE-RUNBOOK.md` |
| 88 | Pruebas por perfil | Verificado mediante pruebas | 1591 | `backend/src/test_workers.py`, `backend/src/test_admin_totp.py`, `desktop/src/pages/RegistrationForm.test.tsx` |
| 89 | Pruebas físicas | Pendiente de homologación | 1597 | `PUESTA-EN-MARCHA.md`, `desktop/src/services/api.ts`, protocolo A-006 en PUESTA-EN-MARCHA.md; ejecución en segundo equipo pendiente |
| 90 | Evidencias | Implementado parcialmente | 1607 | `backend/README.md`, `desktop/README.md`, `backend/docs/ARQUITECTURA.md`, `PROGRESS.md` |
| 91 | Mantenimiento | Implementado parcialmente | 1625 | `backend/src/server_backup.py`, `backend/src/test_migration_artifacts.py`, `RESTORE-RUNBOOK.md`, `PUESTA-EN-MARCHA.md` |
| 92 | Responsabilidades | Implementado | 1639 | `ESPECIFICACION-MAESTRA.md` y `AGENTS.md` |
| 93 | Seguimiento | Implementado | 1643 | `TASKS.md`, `.github/PULL_REQUEST_TEMPLATE.md`, `PROGRESS.md` |
| 94 | GitHub | Implementado parcialmente | 1647 | `.github/workflows/`, PR #15 y #16 integrados, revisión colaborativa por verificar |
| 95 | Presentación académica | Implementado parcialmente | 1651 | `backend/README.md`, `desktop/README.md`, `backend/docs/ARQUITECTURA.md`, `PROGRESS.md` |
| 96 | Defensa | Implementado parcialmente | 1655 | `backend/README.md`, `desktop/README.md`, `backend/docs/ARQUITECTURA.md`, `PROGRESS.md` |
| 97 | Prioridad académica | Implementado | 1673 | `ESPECIFICACION-MAESTRA.md` y `AGENTS.md` |
| 98 | Alcance futuro | Implementado | 1681 | `ESPECIFICACION-MAESTRA.md` y `AGENTS.md` |
| 99 | Control de agentes | Implementado | 1685 | `ESPECIFICACION-MAESTRA.md` y `AGENTS.md` |
| 100 | Finalización | Implementado | 1689 | `TASKS.md`, `.github/PULL_REQUEST_TEMPLATE.md`, `PROGRESS.md` |

### Cómo computar el avance

El denominador es 100 decisiones. Contar por estado mediante las filas de esta sección. Para implementación completa contar Implementado, Verificado mediante pruebas, Pendiente de homologación y Completamente aceptado. Pendiente de homologación se usa cuando la implementación está disponible y falta aceptación física u operativa. Para validación contar solo decisiones con una prueba vinculada al criterio, el commit y el entorno, más las completamente aceptadas. Para homologación contar solo aceptaciones con evidencia del entorno requerido. Una cobertura parcial o un bloqueo no cuenta como cumplimiento completo. La preparación comercial es un resultado de las puertas de TASKS y PUESTA-EN-MARCHA, no el promedio de estas métricas.
