# B-007 — Mapeo de Gastos Generales, Proveedores, Contratos y Pagos

- **Fecha:** 2026-12-03
- **Rama:** `develop/backend-b007`
- **Dependencias:** `B-003` (reglas institucionales de tasas/formatos) y definiciones empresariales aprobadas.

---

## 1. Entidades y Flujos Ya Implementados (Verificados en Código y Pruebas)

| Concepto | Implementación Existente | Permisos | Pruebas Verificadas |
|---|---|---|---|
| **Proveedores** | `contacts('Proveedor')`, `save_contact('Proveedor', ...)`, `set_supplier(rid, cid)` en `core.py` | Lectura: `business`; Escritura: `catalog` (`Cargo Mayor`+) | `test_core.py`, `test_workflows.py::test_supplier_relation_and_inactive_rejection` |
| **Gastos reales en obra** | `expenses(pid)`, `add_expense(pid, category, date, description, value, reference, commitment_id)`, `void_expense(pid, eid, reason)` en `core.py` | `business` con aislamiento por proyecto (`project_assignments` para `Jefe de Terreno`), solo lectura en `Proyecto Finalizado` | `test_project_costs.py`, `test_workers.py` |
| **Compromisos / Órdenes / Contratos simples** | `commitments(pid)`, `add_commitment(pid, category, description, value)`, `close_commitment(pid, cid, reason)` en `academic_features.py` | `business` con aislamiento por proyecto (`cost_project`) | `test_academic_features.py::test_commitments_payment_void_and_close_do_not_double_count` |
| **Pagos parciales vinculados a compromiso** | `add_expense(..., commitment_id=cid)` + tabla `expense_commitments(expense_id, commitment_id)` | Igual que `add_expense`; bloquea pagos que superen `outstanding` | `test_academic_features.py::test_partial_payment_cannot_exceed_reservation` |
| **Control financiero por categoría** | `cost_summary(pid)` (`planned`, `actual`, `committed`, `balance`, `available`) y `active_project_financials()` | `business` con aislamiento por proyecto | `test_project_costs.py`, `test_budget_concurrency.py` |

---

## 2. Faltantes Identificados Pendientes de Definición Empresarial (`B-003` / Propietario)

1. **Gastos Generales institucionales:** Porcentaje o desglose de gastos generales de obra/empresa en presupuestos (depende de reglas institucionales exactas en `B-003`).
2. **Contratos formales con proveedor:** Vínculo directo opcional de `project_commitments` con `contacts(kind='Proveedor')` (actualmente `project_commitments` registra categoría y descripción textual sin FK a `contacts`).
3. **Estados de pago / hitos de contrato:** No existe entidad separada de hitos contractuales ni retenciones; los pagos parciales se registran vía `add_expense(..., commitment_id=...)`.
4. **Aprobación de gastos de Terreno (requisito 28):** Los gastos ingresados por Jefe de Terreno deben quedar pendientes y excluirse del gasto real hasta que Propietario o Cargo Mayor los aprueben. Falta incorporar el estado y el control de aprobación de operaciones propias.
5. **Comprobantes privados (requisito 29):** Falta acreditar la carga de fotografías y PDF en almacenamiento privado y la autorización de acceso por proyecto.

> No se altera el esquema ni se agregan tablas nuevas hasta aprobar las definiciones empresariales de `B-003` y `B-007`.
