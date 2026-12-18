# DECISIONS.md — Decisiones técnicas justificadas

> Registro de decisiones arquitectónicas y de diseño tomadas durante la auditoría y planificación de SEFEL 2.0.
> Formato: **ADR** (Architecture Decision Record) simplificado.

---

## ADR-001: Mantener backend Python existente (no migrar a Node/Rust)

**Fecha**: 2026-11-27
**Estado**: Aceptada

### Contexto
El backend actual (FastAPI + MariaDB) está probado en producción (124 tests de regresión, 80 checks de distribución). La API v1 es estable y el contrato está documentado.

### Decisión
Conservar el backend Python tal cual. Extender solo cuando la nueva interfaz Tauri/React lo justifique documentadamente.

### Justificación
- Riesgo cero de regresión en reglas de negocio críticas (precisión monetaria, inmutabilidad emitidos, concurrencia).
---

## ADR-002: Cliente exclusivamente central (eliminar modo local/SQLite)

**Fecha**: 2026-11-27
**Estado**: Aceptada

### Contexto
RC5 soporta modo local (SQLite) y modo central (API). Requisitos exigen: "Funcionar exclusivamente mediante conexión con una VPS central. Eliminar el modo local del nuevo cliente. Eliminar SQLite como almacenamiento de negocio del cliente."

### Decisión
Nuevo cliente Tauri **solo** modo central. Sin base de datos local de negocio. Preferencias de UI (tema, densidad) en `localStorage` o Tauri store (no SQLite).

### Justificación
- Simplifica arquitectura: un solo código de red, un solo flujo de auth.
- Elimina sincronización local↔central, conflictos, migraciones duales.
- Cumple requisito "utilización simultánea desde distintos computadores".
- Backup central cubre recuperación.

### Consecuencias
- `RemoteStore` pattern obligatorio.
- Health check periódico + indicador conexión en UI.
- Sin cuenta local / sin "Crear cuenta local" en login.
- Offline = solo lectura de caché en memoria + bloqueo escrituras.

---

## ADR-003: Tauri 2 + React + TypeScript + Vite para cliente

**Fecha**: 2026-11-27
**Estado**: Aceptada

### Contexto
Requisitos: "Tauri 2. Rust para operaciones nativas. React. TypeScript estricto. Vite. Tailwind CSS. Motion. Apache ECharts. TanStack Query/Table/Virtual. React Hook Form. Zod. Lucide. Radix UI."

### Decisión
Stack confirmado. Versiones estables mutuamente compatibles. Lockfiles comprometidos.

### Justificación
- Tauri 2: WebView2 (Windows), bundle pequeño, capacidades nativas seguras.
- React 18 + TypeScript strict: ecosistema maduro, tipos para API.
- TanStack Query: cache, invalidación, retry seguro, dedup — crítico para "exclusivamente central".
- Tailwind + tokens centralizados: design system SEFEL Glass consistente.
- ECharts: gráficas financieras nativas, exportación, accesibilidad.

### Consecuencias
- `desktop/` = proyecto Vite + `src-tauri/` = Rust.
- Rust solo para: FS (preferencias, logs), ventana nativa (drag, titlebar), crypto (almacenamiento seguro tokens), updater.
- No lógica de negocio en Rust.

---

## ADR-004: Precisión monetaria — Decimal en backend, decimal.js en frontend

**Fecha**: 2026-11-27
---

## ADR-005: Control de concurrencia optimista (If-Match + revision)

**Fecha**: 2026-11-27
**Estado**: Aceptada

### Contexto
API ya implementa: `X-SEFEL-Revision` header en respuestas, `If-Match` en escrituras. 409 si mismatch. Tests: `test_stale_write_rejected_without_overwrite`.

### Decisión
Frontend **debe** implementar:
1. Leer `X-SEFEL-Revision` en cada respuesta.
2. Enviar `If-Match` en toda mutación (`WRITES`).
3. En 409: refrescar datos, mostrar diff, permitir reintento manual.
4. **No** reintento automático de escrituras.

### Justificación
- Previene sobrescrituras silenciosas (dos usuarios editan mismo presupuesto).
- Backend ya lo soporta nativamente.
- UX: usuario decide cómo fusionar cambios.

### Consecuencias
- TanStack Query `mutation` con `onMutate`/`onError` para manejo 409.
- Cache invalidation tras mutación exitosa.
- UI de conflicto: "Los datos cambiaron en otra sesión. Actualiza y revisa."

---

## ADR-006: Auth — Tokens en memoria, no localStorage

**Fecha**: 2026-11-27
**Estado**: Aceptada

### Contexto
Backend: token URL-safe 32 bytes, SHA-256 hash en BD, TTL 30 min. RC5 `RemoteStore` guarda token en memoria.

### Decisión
- Token en estado React (memoria), **nunca** `localStorage`/`sessionStorage`.
- Persistencia opcional: solo "recordar usuario" (nombre), no token.
- Logout / expiración / 401 → limpiar estado + redirigir login.

### Justificación
- XSS no puede robar token si no está en storage.
- Cumple "No almacenar tokens sensibles en texto plano".
- Sesión expira en 30 min server-side de todos modos.

### Consecuencias
- `AuthProvider` con estado en memoria.
- `api.ts` interceptor adjunta `Authorization: Bearer <token>`.
- Refresh silencioso no implementado (requiere refresh token backend — no existe).

---

## ADR-007: Design System — Tokens centralizados (SEFEL Glass)

**Fecha**: 2026-11-27
**Estado**: Aceptada

### Contexto
Requisitos: "Crear tokens de diseño centralizados. No distribuir colores, tamaños y espaciados arbitrarios." Paleta dark/light, tipografía Inter/Geist/Segoe UI Variable, glassmorphism.

### Decisión
- `src/theme/tokens.ts`: colors, spacing, radius, shadows, transitions, typography, z-index.
- `src/theme/global.css`: CSS variables derivadas de tokens + `@tailwind base/components/utilities`.
- Componentes base en `src/components/ui/` (Button, Input, Table, Card, Modal, etc.) consumen tokens.
- Modo dark/light/sistema: `class` strategy en `<html>` + `data-theme` attribute.

### Justificación
- Consistencia visual garantizada.
- Cambio de tema global = 1 línea.
- Accesibilidad: tokens incluyen focus-visible, contrast ratios WCAG AA.
- Animaciones reducidas: `prefers-reduced-motion` respeta tokens.

### Consecuencias
- Nada de `bg-red-500` hardcoded en componentes.
- `className={cn(styles.button, variants.primary)}` pattern.
---

## ADR-009: Navegación — Sidebar colapsable + Topbar + Bottombar

**Fecha**: 2026-11-27
**Estado**: Aceptada

### Contexto
Requisitos: Sidebar con logo, 10 secciones, plegable. Topbar: breadcrumb, título, buscador global, notificaciones, conexión, perfil, controles ventana. Bottombar: estado conexión, versión cliente/servidor, sync status.

### Decisión
- Layout: `AppLayout` (React) = Sidebar + Topbar + Outlet + Bottombar.
- Sidebar: `w-64` expandido / `w-16` colapsado (solo iconos). Transición 200ms.
- Topbar: titlebar personalizada Tauri (drag region) + botones nativos (min/max/close) via `tauri-plugin-window-state` o custom.
- Bottombar: fija, altura 28px, info solo lectura.

### Justificación
- Patron desktop estándar (VS Code, Linear, Figma).
- Responsive: sidebar colapsa en < 1024px.
- Accesibilidad: `nav` landmark, `aria-label`, focus management.

### Consecuencias
- `src/layouts/AppLayout.tsx` + `src/components/layout/` (Sidebar, Topbar, Bottombar).
- Tauri `drag-drop` region en topbar (`data-tauri-drag-region`).
- React Router v6 para routing.

---

## ADR-010: Tabla de recursos/partidas/APU — TanStack Table + Virtualización

**Fecha**: 2026-11-27
**Estado**: Aceptada

### Contexto
Requisitos: "TanStack Table para tablas avanzadas. TanStack Virtual cuando el volumen de registros justifique virtualización."

### Decisión
- `useReactTable` con column defs tipadas (desde `api.ts` types).
- Features: sorting, filtering, pagination (server-side via API), row selection, column resize, sticky header.
- Virtualización: `@tanstack/react-virtual` si > 500 filas (configurable).
- Columnas numéricas: `align: 'right'`, formato CLP.

### Justificación
- TanStack Table headless = control total de markup (glassmorphism compatible).
- Virtualización evita render de miles de filas (performance notebooks).
- Server-side pagination: API ya soporta `search`, `category` filters; añadir `limit`/`offset` si necesario.

### Consecuencias
- `src/hooks/useResourcesTable.ts`, `useItemsTable.ts`, etc.
- Column defs centralizadas en `src/features/*/columns.ts`.
- API extension: añadir `limit`/`offset` a `resources`, `items`, `apus` si volumen > 1000.

---

## ADR-011: Gráficas — Apache ECharts con tema SEFEL

**Fecha**: 2026-11-27
**Estado**: Aceptada

### Contexto
Requisitos: "Apache ECharts para gráficas." 8 tipos listados (barras, líneas, donut, etc.). Dark/light, tooltips, leyendas, filtros, exportación.

### Decisión
- `echarts` + `echarts-for-react` wrapper.
- Tema custom `sefecolors.json` derivado de tokens (dark/light).
- Wrapper `Chart` component: `options`, `data`, `loading`, `error`, `onDownload`.
- Datos: transformar API response → series ECharts en hooks (`useChartData`).

### Justificación
- ECharts: rico, performante, accesible, exporta PNG/SVG.
- Tema sincronizado con design system.
- Tree-shaking: importar solo charts necesarios (`import 'echarts/charts/BarChart'`).

### Consecuencias
- `src/components/charts/` (BarChart, LineChart, DonutChart, etc.).
- Hook `useBudgetEvolution`, `useCostDistribution`, etc.
- Lazy load: `dynamic(() => import('./charts/...'), {ssr: false})`.
---

## B-049 · Inventario previo a revertir el actualizador histórico · 2026-12-04

La reversión 6→5 exige que coincidan las tablas presentes, las tablas originales y nuevas del informe y las huellas de datos. El marcador `sefel_metadata` se incluye en el inventario. Una migración posterior que añade una tabla requiere revisión antes de cambiar el marcador. Mantener la ventana operativa de mantenimiento.

## ADR-013: Migraciones BD — Solo versionadas, probadas, con rollback

**Fecha**: 2026-11-27
**Estado**: Aceptada

### Contexto
Requisitos: "Toda modificación necesaria del esquema debe realizarse mediante migraciones versionadas, verificadas en una base de datos aislada, con respaldo y procedimiento de recuperación."

### Decisión
- No migraciones automáticas en arranque.
- Migraciones = scripts SQL versionados (`migrations/001_description.sql`, `002_...`).
- Aplicar manualmente en staging → test → prod.
- Rollback: script inverso + backup previo.
- `sefel_metadata.schema_version` trackea versión actual.

### Justificación
- Control total, auditable, sin sorpresas en prod.
- Compatible con `migrate_to_maria.py` workflow existente.
- Evita "drift" entre entornos.

### Consecuencias
- Directorio `backend/migrations/` en repo.
- Documento `DEPLOYMENT.md` con procedimiento.
- CI: validar que migraciones aplican limpio en BD vacía.

---

## ADR-014: Sin telemetría externa / Sin IA obligatoria

**Fecha**: 2026-11-27
**Estado**: Aceptada

### Contexto
Requisitos: "No incorporar telemetría externa sin autorización. No enviar información de clientes... a servicios externos. El proyecto no debe depender de FreeLLMAPI ni de ningún proveedor de IA para funcionar."

### Decisión
- Zero telemetría por defecto. Opt-in futuro documentado.
- No llamadas a APIs externas (Sodimac reference es local/cache, no obligatoria).
- Logs locales only (Tauri `log` plugin → archivo local).

### Justificación
- Privacidad empresarial / cumplimiento normativo.
- Funcionamiento offline (excepto API central) garantizado.
- FreeLLMAPI solo herramienta dev, no runtime.

### Consecuencias
- `tauri.conf.json`: `allowlist` mínimo (fs, window, shell, updater, http).
- CSP restrictiva: `connect-src 'self' https://api.sefel.cl` (dominio configurado).
- No `analytics`, `sentry`, `crashlytics` sin approval.

---

## ADR-015: Testing — Vitest + RTL + Playwright + Tauri driver

**Fecha**: 2026-11-27
**Estado**: Aceptada

### Contexto
Requisitos: "Vitest. React Testing Library. Playwright para interfaz web. Mecanismos compatibles Tauri/Windows para EXE real. Distinguir pruebas navegador vs EXE compilado."

### Decisión
- Unit/Component: `vitest` + `@testing-library/react` + `jsdom`.
- Integration (API real): `vitest` + `msw` (mock) + BD test aislada.
- E2E Web: `playwright` (chromium) contra `npm run dev`.
- E2E Desktop: `playwright` + `tauri-driver` (o `webdriverio` + Tauri WebDriver) contra `SEFEL.exe`.
- Cobertura mínima: 80% statements, 70% branches.

### Justificación
- Vitest: rápido, compatible Vite, TypeScript nativo.
- Playwright: cross-browser, good Tauri support via WebDriver.
- Separar "funciona en navegador" vs "funciona en EXE" (WebView2 differences).

### Consecuencias
- `desktop/tests/` structure: `unit/`, `integration/`, `e2e-web/`, `e2e-desktop/`.
- CI: `npm run test`, `npm run test:e2e`, `npm run test:desktop`.
- `TEST-REPORT.md` generado en CI.

---

## ADR-016: Configuración servidor — Archivo de despliegue, no hardcoded

**Fecha**: 2026-11-27
**Estado**: Aceptada

### Contexto
Requisitos: "Configurar la URL base de la API mediante una configuración de despliegue controlada. No permitir que usuarios sin autorización cambien arbitrariamente la dirección del servidor de producción."

### Decisión
- `desktop/src-tauri/tauri.conf.json`: `build.beforeBuildCommand` inyecta `VITE_API_BASE_URL` desde env var / archivo config.
- Runtime: `import.meta.env.VITE_API_BASE_URL` (compile-time).
- Usuario **no** puede cambiar en UI (solo admin via reinstall / config file protegido).
- Desarrollo: `.env.local` con `VITE_API_BASE_URL=https://localhost:8766/v1`.

### Justificación
- Seguridad: evita "man-in-the-middle" por configuración maliciosa.
- Build reproducible: URL embebida en build.
- Cambio de VPS = nuevo build + distribución.

### Consecuencias
- `vite.config.ts`: `define: { 'import.meta.env.VITE_API_BASE_URL': JSON.stringify(process.env.VITE_API_BASE_URL) }`.
- Documentar en `DEPLOYMENT.md`: `VITE_API_BASE_URL=https://sefel.duckdns.org/v1 tauri build`.

---

## ADR-012: Distribución — SEFEL.exe portable + instalador alternativo

**Fecha**: 2026-11-27
**Estado**: Aceptada

### Contexto
Requisitos: "Único archivo EXE, preferiblemente portable. Si no viable, instalador EXE autocontenido. WebView2 dependency. SHA-256. Firmar (claves dev separadas)."

### Decisión
- Target: `tauri build` → `SEFEL.exe` (NSIS installer) + `SEFEL-portable.exe` (zip).
- `tauri.conf.json`: `bundle.targets = ["nsis", "updater"]` + `externalBin` para portable.
- WebView2: `fixedVersion` apuntando a versión conocida compatible (ej. 124.x). Bootstrapper en NSIS.
- Firmado: `tauri.signer` con certificado dev (pfx en CI secrets, no en repo).
- SHA-256: script post-build genera `SHA256SUMS.txt`.

### Justificación
- Portable preferido para "sin instalación admin".
- NSIS fallback para WebView2 auto-install.
- Updater Tauri preparado (canal dev / prod separado).

### Consecuencias
- CI: `tauri-action` en GitHub Actions (Windows latest).
- Artifacts: `.exe`, `.msi` (opcional), `SHA256SUMS.txt`.
- `tauri.conf.json` `identifier: "cl.sefel.desktop"`, `version` desde `package.json`.
- Storybook opcional para documentar componentes.

---

## ADR-008: PDF generado solo en servidor

**Fecha**: 2026-11-27
**Estado**: Aceptada

### Contexto
RC5: `document_bytes` rechaza `content` externo (403). PDF generado con `reportlab` en backend. Frontend solo recibe bytes y guarda/abre.

### Decisión
Mantener igual. Cliente Tauri:
- `GET /v1/call` → `document_bytes` → recibe `Uint8Array` (wire bytes).
- `blob = new Blob([bytes], {type: 'application/pdf'})`.
- `saveAs(blob, 'Presupuesto-XXX.pdf')` o `window.open(URL.createObjectURL(blob))`.

### Justificación
- PDF canónico = verdad única. No hay riesgo de PDFs distintos cliente vs servidor.
- `reportlab` no corre en WebView2.
- Backend valida: `%PDF-` header, tamaño < 20MB.

### Consecuencias
- Frontend no depende de `reportlab` ni fuentes PDF.
- `file-saver` npm package para descarga.
- Indicador carga mientras backend genera.
**Estado**: Aceptada

### Contexto
RC5 usa `Decimal` (Python) + `ROUND_HALF_UP` 2 decimales. Wire format: `{"$decimal": "12345.67"}`. Tests cubren: $0.49 × 100 = $49.00 (no $48.99).

### Decisión
- Backend: `Decimal` (ya implementado).
- Frontend: `decimal.js` para todo cálculo/display monetario. **Nunca** `number`/`float`.
- API: wire format `{"$decimal": "..."}` ida y vuelta.
- Formato display: `es-CL` (punto miles, coma decimal: `$ 1.234.567,89`).

### Justificación
- Evita errores de punto flotante (IEEE 754) en dinero.
- Consistencia cliente-servidor: mismo redondeo, misma precisión.
- Tests existentes validan comportamiento.

### Consecuencias
- Dependency `decimal.js` en `package.json`.
- Helpers `money.ts`: `toDecimal()`, `formatCLP()`, `parseCLP()`.
- Zod schemas validan strings monetarios, no numbers.
- Equipo conoce Python; no hay ganancia inmediata en reescribir.
- API ya soporta control de concurrencia optimista (`If-Match`), auth JWT-like, rate limiting, validación estricta.
- Migración futura posible sin breaking changes si se mantiene contrato.

### Consecuencias
- Cliente Tauri debe hablar HTTP/JSON con API existente.
- Tipos TypeScript generados desde contrato real (no inventado).
- Backend sigue en VPS Windows con uvicorn + proxy inverso (nginx/IIS).
## Decisión operativa: entrega para revisión — 2026-11-27
Se conserva la implementación pendiente y se separa en commits por propósito para permitir revisión del compañero sin mezclar SQL y binarios con el código de interfaz. Los fallos de lint y formato se registran explícitamente; esta entrega no acredita aprobación de calidad ni validación de los ejecutables. El respaldo local no se versiona por ser un duplicado de trabajo.

## Corrección de auditoría — 2026-11-27

Se aplica ADR-006 con autenticación exclusivamente en memoria y rol confirmado. ADR-004 se aplica a la presentación mediante un helper Decimal común. ADR-016 fija la URL en producción mediante VITE_API_BASE_URL; el override local queda disponible en desarrollo. Las decisiones de negocio pendientes se conservan hasta contar con el acuerdo vigente. Las bases se retiran del índice sin reescribir el historial ni rotar cuentas compartidas.

El usuario delegó la decisión sobre H04/H06. Se permite cliente vacío al guardar borradores y se habilita consulta de Recursos, Partidas y APU a business. Las mutaciones requieren catalog en formularios y acciones. La emisión y validación efectiva del servidor deben comprobarse en RC5.

## Persistencia del costo unitario derivado · 2026-12-04

La representación de `budget_lines.unit_price` en MariaDB conserva el costo derivado como texto decimal no negativo. B-025 valida esa representación en la base. `Decimal` conserva la precisión de D-01 y aplica `ROUND_HALF_UP` en los importes finales.

## H09 — responsabilidad de la precondición del formulario — 2026-11-28

Las pruebas confirman que If-Match del RC5 rechaza la versión original obsoleta. Se conserva el contrato existente y se incorpora su prueba con dos instancias y dos sesiones. El cliente debe capturar la revisión junto a los datos del formulario. La implementación en archivos de A queda sujeta a su coordinación o autorización expresa del usuario. Referencia de integración en backend/docs/H09-CONCURRENCIA.md.

## Validación de emitidos antes de restaurar · 2026-12-04

En la importación SQLite a MariaDB, comprobar los subtotales congelados y la huella de los PDF guardados antes del DDL. Preservar el historial y las cotizaciones cuyo PDF sigue pendiente de generación.

## Definiciones del destino de una restauración lógica · 2026-12-04

B-040 utiliza el esquema de instalación de SEFEL para crear las tablas MariaDB. Las tablas, columnas y referencias del SQLite se validan como datos de origen. Los índices, valores por defecto y restricciones adicionales de una instalación local no se reproducen en el destino. La copia original conserva esas definiciones para una revisión posterior.

## Especificación maestra · 2026-11-30

ESPECIFICACION-MAESTRA.md conserva íntegramente el documento aprobado y sustituye decisiones anteriores incompatibles. La visibilidad pública, el registro sin invitación con aprobación y las restricciones por proyecto se registran como objetivos de aceptación hasta que se compruebe su aplicación.

## Estado temporal del restablecimiento de contraseña · 2026-12-04

Guardar en MariaDB una huella por trabajador activo. Consumir el código, cambiar la contraseña y avanzar la versión de autenticación en la misma transacción. Mantener los códigos fuera del respaldo lógico SQLite. Conservar la recuperación por consola del propietario y acordar el contrato de acceso con A antes de habilitar rutas HTTP.

## Integridad documental al registrar un envío · 2026-12-04

B-033 comparte la comprobación SHA-256 entre la descarga del PDF emitido y el registro de su envío. La lectura y verificación se ejecutan en la transacción que registra el envío, antes de crear el proyecto y escribir el evento. Se conserva el RPC existente y la etapa comercial en que se crea el proyecto.

## Autorización de proyectos asignados · 2026-11-30

Se comprueba la asignación vigente en el servidor al listar y al operar por identificador. Solo el propietario asigna o retira proyectos. Los datos de identidad de las asignaciones se excluyen de la exportación comercial.

## Segundo factor administrativo · 2026-11-30

El despliegue de presentación debe iniciar con --admin-totp-key apuntando a una clave Fernet privada. Con esa opción, ambos perfiles administrativos requieren un código y las sesiones previas sin segundo factor quedan bloqueadas. La inscripción revoca sesiones y reemplaza los códigos de recuperación. El almacenamiento de la clave se mantiene separado de la base de sesiones.

## Jerarquía de bloqueos administrativos · 2026-12-04

Validar el actor y la cuenta objetivo en la misma transacción que modifica el bloqueo. Con una instalación que tiene propietario, reservarle la gestión de bloqueos administrativos. En una instalación histórica sin propietario, conservar la delegación existente al perfil de seguridad.

## Decimales de celdas numéricas de Excel · 2026-12-04

Convertir las celdas numéricas a texto decimal antes de aplicar la validación de dominio. Mantener las escalas fijadas para precios, consumos y factores. La importación rechaza las filas que exceden esas escalas y presenta sus errores en la vista previa.

## Compatibilidad del vencimiento de sesiones · 2026-12-04

B-037 fija una fecha tope a las sesiones antiguas que carecen de fecha de inicio registrada. Usa el menor plazo entre el vencimiento existente y treinta minutos desde la actualización. La consulta de sesiones, la renovación por actividad y la limpieza aplican esa fecha tope a partir del primer arranque.

## Compatibilidad de registro · 2026-11-30

El cliente actualizado no genera ni pide invitaciones. La API mantiene temporalmente el contrato anterior para clientes existentes y conserva la aprobación administrativa.

## Navegación de Administración · 2026-11-30

Solicitudes y trabajadores se coloca al inicio y las herramientas de cuentas, auditoría y red quedan en pestañas del mismo panel. Los campos y encabezados del listado usan los colores del tema.
## Referencia de cotización

La cabecera replica la organización de la planilla original. Los importes y documentos ya almacenados conservan su fuente y formato histórico.

## Recuperación de GitHub Actions · 2026-11-30

Conservar los workflows y los siete controles de main. El PR #11 consolidó los commits de registro comercial, Administración y cotizaciones y confirmó sus ejecuciones automáticas antes de la integración.

## Registro de respaldo publicado en el monitor · 2026-12-04

Usar la marca SHA-256 del proceso de respaldo como señal de publicación. La API comprueba su formato y vigencia frente al SQLite al publicar la métrica. El cotejo de toda la huella y la comprobación de integridad pertenecen al ensayo de restauración.

## Legibilidad de gráficos del catálogo · 2026-11-30

Se asigna un color estable a cada categoría canónica de recurso. Las leyendas desplazables mantienen espacio para el gráfico y la tabla conserva el detalle completo. El lienzo recibe una proyección numérica para dibujar, mientras que las etiquetas monetarias usan el formato de dominio sobre el valor original. Los informes muestran un estado vacío cuando no existen valores que graficar.

## B-046 · Verificación de la importación SQLite a MariaDB · 2026-12-04

Leer e insertar cada fila de origen y comprobar el destino con el cursor MariaDB sin búfer. La firma canónica conserva el orden por JSON y calcula SHA-256 sobre los bytes de cada fila separados por saltos de línea. Para los BLOB se ordena solo su representación con huella y longitud. El verificador conserva las representaciones canónicas de una tabla para ordenarlas.

## Archivos de la migración SQLite a MariaDB · 2026-12-04

Reservar rutas exclusivas para informes y archivos privados de provisión antes de crear estructuras en MariaDB. Crear cada copia previa SQLite mediante un nombre único. Conservar una copia previa terminada aunque después falle la importación. Eliminar el informe reservado si la operación termina con error.

## Integridad de un adjunto al confirmar un reenvío · 2026-12-04

Comprobar el tamaño y SHA-256 del archivo almacenado antes de confirmar un reenvío idéntico. Si difiere, devolver un error de integridad y conservar los datos para revisión.

## B-048 · Orden de validación en la provisión MariaDB · 2026-12-04

La provisión conserva sus comprobaciones de esquema y usuario disponibles. Aplaza la creación del destino hasta después de validar y copiar el mismo snapshot SQLite que se importará. En la integración con B-047 se conserva la reserva por base durante toda la operación, desde las comprobaciones de destino hasta la concesión de permisos.

## Definidores en restauración nativa · 2026-11-30

La restauración aislada debe reproducir las identidades bloqueadas y sus permisos acotados antes de certificar los disparadores. El rollback de aplicación se hace por el proxy mientras ambos ejecutables sean compatibles con el mismo esquema.

El 4 de diciembre, B-022 añadió una comprobación de solo lectura sobre la copia restaurada. El resultado distingue la integridad de las definiciones y la preparación de sus cuentas. La prueba funcional del emitido sigue formando parte de la aceptación del procedimiento.

## Tablas de Presupuestos y Administración · 2026-11-30

Las tablas consumen los colores del tema para conservar contraste. Las columnas económicas mantienen cifras tabulares en una línea y admiten desplazamiento horizontal en ventanas estrechas. La auditoría permite leer el detalle largo dentro de la fila.

## B-050 · Publicación del informe de actualización histórica · 2026-12-04

Reservar las rutas nuevas antes de la copia y el DDL. Si existe un informe de actualización previa para el mismo destino, escribir el reemplazo en un archivo temporal vecino y publicar tras cerrar su escritura. Obtener el informe publicado antes de cambiar el marcador de esquema.

## Estado de seguridad durante la recuperación · 2026-12-04

Conservar el estado de la API y la clave del segundo factor al volver a abrir el servicio con otra base MariaDB. Revocar de forma transaccional las sesiones del archivo de estado antes del arranque. El proceso conserva las inscripciones, la política de inactividad, las restricciones de IP y el consumo de códigos de recuperación. Aplicar el mismo procedimiento si se revierte el cambio de base.

## Movimiento por capas · 2026-12-01

Separar el ancho de layout del desplazamiento visual al cambiar el menú. Mantener su interpolación física en el indicador y bloquear interacción y foco de la ruta saliente. La preferencia del sistema se observa en vivo junto con la preferencia de SEFEL. La caché autenticada y los permisos conservan su ciclo de vida habitual.

## Organización de dos desarrolladores · 2026-12-03

Bastián (A) y Richard (B) tienen límites técnicos y operativos complementarios. AGENTS es la entrada canónica. TASKS dirige la ejecución y la matriz registra trazabilidad. Solo A administra VPS y publica. La evidencia pública se mantiene sanitizada. Se conservan un único producto y un contrato API compartido.

La protección observada de main exige siete controles, deshabilita force push y borrado y configura cero aprobaciones. Mantenerla. Propuesta para A: cuando se confirme que ambos colaboradores pueden revisar y que no se bloquean las intervenciones urgentes, evaluar una aprobación en cambios conjuntos de contrato, datos o seguridad. Registrar la decisión y aplicar cambios de permisos o reglas únicamente con autorización específica.

## B-047 · Exclusión entre importaciones al mismo destino MariaDB · 2026-12-04

La conexión que escribe en MariaDB adquiere un bloqueo nombrado asociado al nombre de la base. La provisión inicia la reserva antes de crear el esquema y usa la misma conexión para importar y conceder los permisos. El bloqueo se adquiere sin espera, dura durante los commits implícitos de DDL y finaliza al cerrar la conexión. Mantener el requisito de destino vacío y la ventana operativa de restauración.

## Lectura consistente del respaldo MariaDB · 2026-12-04

El exportador usa una transacción de solo lectura en `REPEATABLE READ` con snapshot consistente para las tablas InnoDB. Mantiene el bloqueo de las operaciones del servicio durante la exportación. Conservar el formato SQLite, la huella `.sha256` y la compatibilidad con el snapshot de la migración histórica 5→6. La exportación incremental limita la memoria de Python al procesamiento de filas y a los bloques de lectura del archivo.
## B-051 · Bytes comprobados en la restauración lógica · 2026-12-04

Si el respaldo tiene un archivo vecino `.sha256`, `migrate` y `provision` verifican la copia temporal por bloques y abren ese SQLite durante toda la importación. Así el WAL del origen y los cambios posteriores de su ruta quedan fuera de la lectura comprobada. Los archivos SQLite históricos sin huella conservan su flujo de importación. El procedimiento y el espacio temporal requerido quedan en [RESTORE-RUNBOOK.md](RESTORE-RUNBOOK.md).

## B-052 · Comprobación de los períodos al restaurar · 2026-12-04

El importador usa las reglas de calendario de emisión para comparar el plazo y las fechas de cada vigencia guardada. Exige que el presupuesto asociado esté emitido. Los respaldos anteriores con tablas de vigencia vacías siguen siendo compatibles. El diagnóstico precede a cualquier cambio en el esquema de destino.

## B-053 · Equivalencias de unidades de cotización · 2026-12-04

Las referencias y las ofertas manuales reconocen las grafías m2/m² y m3/m³ como la misma unidad. La conversión g a g usa factor uno, igual que las demás unidades admitidas. El cálculo conserva la moneda, la base, la precisión y las unidades originales de cada registro.

## B-054 · Cuenta registrada en la bitácora · 2026-12-05

La observación guarda la cuenta autenticada junto con el nombre visible. Ambas conservan la atribución de la escritura cuando se revoca el acceso de la cuenta o cambia su nombre visible. La migración conserva los registros anteriores con cuenta nula. La visibilidad de este dato se coordina en el contrato de bitácora del issue #53.

## B-055 · Integridad del adjunto durante todo su uso · 2026-12-05

Descarga, reintento de carga, diagnóstico y restauración comparten la verificación del nombre, extensión, tipo, firma de formato, secuencia de fragmentos, tamaño y SHA-256. El diagnóstico y la restauración procesan los fragmentos por bloques. La validación completa de PDF e imágenes se aplica cuando se carga un archivo.

## B-056 · Elegibilidad de PDF y obras al restaurar · 2026-12-05

La restauración aplica las condiciones de emisión y envío ya vigentes. Un PDF archivado o un proyecto requiere un presupuesto emitido. Lectura, restauración y diagnóstico verifican tamaño, prefijo PDF y SHA-256. El límite previo de 20 MB se aplica antes de recuperar el archivo archivado. Las cotizaciones emitidas que esperan la generación del PDF siguen siendo restaurables.

## B-057 · Igualdad de unidad en los catálogos · 2026-12-05

Las comparaciones de unidades de Recursos, APU y Partidas reutilizan las equivalencias m2/m² y m3/m³ del comparador. Se conservan los símbolos guardados y los consumos y factores ingresados. La igualdad opera al asociar y detectar duplicados. El catálogo sigue rechazando relaciones entre unidades distintas, como área y volumen.

## B-058 · Vincular la confirmación con el contenido del movimiento · 2026-12-05

La huella normalizada de una alta se vuelve a calcular con los campos financieros persistidos y el vínculo con su compromiso, cuando corresponde. La comprobación incluye cuenta y proyecto. La revisión, el cierre y la anulación dejan disponible la confirmación original. Restauración y auditoría usan la misma comprobación que el reintento.

## B-059 · Historial de revisión válido en restauración · 2026-12-05

Antes de crear tablas, la restauración verifica autoría, metadatos y estado de cada revisión. El diagnóstico SQLite usa la misma comprobación. Los pendientes retirados y los gastos reconocidos anteriores a la migración 009 se conservan de acuerdo con las reglas vigentes. La comprobación evita atribuir retrospectivamente permisos según el rol actual de cada cuenta.

## B-060 · Separar el estado de reintentos de la descarga empresarial · 2026-12-05

La descarga empresarial elimina las confirmaciones de reintento junto con las identidades. La clave identifica una solicitud dentro de una cuenta y su operación. Los gastos, compromisos e importes siguen siendo datos empresariales. El respaldo completo conserva las confirmaciones para recuperar el funcionamiento de la instalación original.

## B-061 · Confirmar la sesión bajo el bloqueo del servicio de datos · 2026-12-05

La API comprueba la vigencia antes de abrir el almacén y la verifica de nuevo antes de despachar la operación. Cuando la solicitud declara actividad, la segunda comprobación y la renovación se ejecutan en una sola transacción del estado de sesiones. El reloj se consulta después de adquirir el bloqueo de escritura y la renovación sigue limitada por la vigencia absoluta. Compatible con el contrato de sesión v1 y con las sesiones vigentes antes de la actualización.

## B-062 · Validar las observaciones antes de restaurarlas · 2026-12-05

El respaldo aplica la misma validación de texto que el alta y comprueba el responsable visible y la fecha en UTC. Se conservan los registros tal como fueron guardados. La atribución de cuenta puede estar ausente en respaldos anteriores a la migración 014 y en exportaciones empresariales.

## B-063 · Conciliar el historial de precios con las ofertas registradas · 2026-12-05

El costo aprobado usa la oferta archivada y la unidad guardada en la decisión. La auditoría de respaldo y la restauración comparten la conversión decimal del comparador. La elegibilidad actual del proveedor o recurso no modifica una decisión histórica. Los cambios manuales carecen de oferta vinculada y se conservan.

## B-064 · Compartir la validación de vigencia del respaldo · 2026-12-05

La auditoría agrupa los hallazgos de configuración y períodos de vigencia. La restauración informa el primer hallazgo antes de crear tablas. Ambas aplican las fechas y los límites del dominio, incluidas las cotizaciones históricas emitidas.

## B-065 · Conservar el significado de la cubicación al duplicar · 2026-12-05

La duplicación mantiene cantidades e interpreta las grafías con la misma normalización que usa el catálogo. Si una unidad cambió, se detiene la duplicación antes de guardar la partida incompatible. Las partidas compatibles siguen tomando los precios vigentes.

## B-066 · Revalidar los vínculos de importación y su contenido · 2026-12-05

El resumen de la vista previa incorpora los precios y componentes de los registros que resuelve cada lote. Las consultas agrupan esas dependencias por identificador y la confirmación vuelve a generarlas dentro de su transacción. Una vista previa anterior al cambio debe generarse nuevamente.

## Actualización organizativa · 2026-12-12

La organización histórica A/B queda sustituida por un único responsable de todas las áreas. Se mantienen las atribuciones y evidencias anteriores, la protección de ramas, la revisión técnica verificable y las autorizaciones específicas para producción.
## Precio de venta con IVA y PDF comercial

El total comercial de un borrador se persiste como importe bruto opcional y gastos generales. Si el bruto es manual, la utilidad se obtiene del neto menos costo directo y gastos generales. El presupuesto emitido conserva el desglose exacto junto a su cabecera y los subtotales D-01 siguen congelados por partida. El PDF de nueva emisión usa el desglose congelado. El PDF histórico sigue el mismo mecanismo de almacenamiento y huella.
