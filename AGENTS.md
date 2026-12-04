# SEFEL · Instrucciones permanentes

## Inicio de sesión de trabajo

1. Lee este archivo e identifica si actúas como A o B a partir del encargo o de la asignación confirmada. Si falta esa información, revisa el repositorio en modo lectura hasta aclararla.
2. Comprueba `git status -sb`, rama y cambios locales. Ejecuta `git fetch origin` y compara con `origin/main` sin sobrescribir trabajo existente.
3. Lee [TASKS.md](TASKS.md), el último bloque de [PROGRESS.md](PROGRESS.md) y [KNOWN-ISSUES.md](KNOWN-ISSUES.md). Consulta los requisitos y la evidencia de la tarea.
4. Selecciona la tarea disponible de mayor prioridad dentro de tu responsabilidad. Registra quién trabaja, la rama y el siguiente paso antes de editar.

## Responsables vigentes

| Rol | Propiedad principal | Herramientas |
|---|---|---|
| A · Bastián | `desktop/`, React, Tauri, Rust, WebView2, UX, integración final, infraestructura, despliegue, distribución y homologación comercial | Codex y Antigravity opcional |
| B · Richard | `backend/`, `database/`, Python, API, MariaDB, lógica y seguridad del servidor, migraciones, reportes, PDF, precios y pruebas backend | Codex |

Solo A administra la VPS y publica versiones oficiales. B trabaja en FastAPI y MariaDB locales aisladas con datos sintéticos y entrega a A procedimientos reproducibles cuando se necesita producción. B no recibe credenciales, acceso remoto, secretos ni respaldos privados de producción. La VPS aloja servicios ajenos a SEFEL. Queda fuera de alcance inspeccionarlos, modificarlos o reiniciarlos. Cualquier operación de VPS por un agente requiere autorización específica de A.

Las instrucciones de desarrollo individual anteriores quedan superadas. Un agente trabaja en su propia rama y copia de trabajo, sin editar simultáneamente los mismos archivos que otro. Antigravity sigue estas mismas reglas. Ante un cambio transversal acuerda primero [API-CONTRACT.md](API-CONTRACT.md), incluyendo motivo, endpoint, campos, permisos, errores y compatibilidad. A y B pueden avanzar en paralelo con ese contrato.

## Ciclo y control de cambios

- Inspecciona, identifica, reproduce, implementa, prueba, corrige, verifica, registra, crea commit y continúa con la siguiente tarea disponible del rol. Ante un bloqueo registra qué se intentó, comprobaciones, dependencia, responsable, riesgo, procedimiento y trabajo independiente.
- Parte de main actualizado en una rama por tarea. Conserva autoría y contribuciones. Integra mediante PR con requisitos, cambios, pruebas y resultados, riesgos, dependencias, compatibilidad, migración y reversión. Respeta la protección vigente y las comprobaciones obligatorias. No escribas directamente en main, no hagas force push y no cambies permisos sin autorización.
- Después de cada push, consulta los PR abiertos de tu rol y el estado de los controles obligatorios para el SHA vigente. Sigue las ejecuciones activas mientras avanzas con tareas independientes. Si un control falla, revisa el registro, reproduce la causa, corrige en la rama del PR y vuelve a verificar. Si una dependencia externa impide corregir, registra responsable, causa y siguiente acción. Una prueba omitida por un fallo anterior queda pendiente. Integra solo después de que los controles obligatorios del SHA vigente y la revisión aplicable estén aprobados.
- Coordina cambios en los workflows entre A y B mediante GitHub y una sola rama de CI. Actualiza cada PR desde main cuando le corresponda integrar o necesite un cambio de base. Evita sincronizar todas las ramas tras cada merge. Las suites completas se ejecutan en PR hacia main, push a main y bajo ejecución manual. El escaneo de secretos conserva también la cobertura de pushes de ramas y etiquetas. Los nuevos commits de un PR sustituyen sus ejecuciones obsoletas. Las ejecuciones manuales y los commits de main conservan su validación independiente.
- Antes de cerrar, comprueba criterios, reglas de negocio, controles, pruebas y regresiones. Registra fecha, rol, requisito, causa, corrección, archivos, commit, entorno, resultado esperado y obtenido, evidencia y límites. Actualiza TASKS y PROGRESS con rama, último commit, pendientes y próxima acción. Actualiza DECISIONS para cambios técnicos y KNOWN-ISSUES para incidencias reproducibles.
- Continúa mientras haya trabajo autorizado ejecutable. Cierra la sesión por trabajo disponible completado, límite de ejecución o recursos, ausencia de autorización o recursos, riesgo fuera del alcance u orden expresa. La homologación comercial pendiente debe quedar visible.

### Entrega de bloques funcionales de A

- A trabaja en su rama de desarrollo y conserva avances mediante commits locales coherentes. Agrupa cambios relacionados y abre el PR cuando el bloque esté terminado y estable.
- Antes de abrirlo, ejecuta las pruebas locales pertinentes, corrige los fallos y verifica contrato del backend, seguridad, integridad y regresiones. Sincroniza con main al preparar la integración y vuelve a comprobar los cambios que afecte esa sincronización.
- Mantén un solo PR activo de A. Si una dependencia técnica exige otro, regístrala en TASKS.md. Tras publicar, comprueba los controles obligatorios del SHA vigente e integra cuando estén aprobados y la integración esté autorizada. Durante CI, avanza en tareas locales independientes. Consulta los resultados al cambiar de estado e inspecciona los registros cuando haya fallos.
- Richard conserva la responsabilidad de supervisar, corregir e integrar sus PR. A coordina dependencias mediante el contrato API y el tablero de tareas.

### Eficiencia y comunicación

- Prioriza la implementación y las pruebas. Busca antes de leer y consulta únicamente los fragmentos pertinentes. Filtra los registros a errores y señales útiles. Supervisa compilaciones y pruebas con scripts de sondeo acotado y consulta GitHub cuando haya una decisión de integración o un resultado que atender.
- Comunica tareas terminadas, bloqueos reales o autorizaciones indispensables. Limita cada avance a 50 palabras salvo problemas críticos. Evita anunciar comprobaciones individuales, narrar el proceso o repetir resultados.
- Registra la evidencia técnica en los archivos de seguimiento. Conserva la calidad del código, la cobertura de pruebas y los controles de seguridad.

## Reglas técnicas

- Un único producto SEFEL. Cliente Windows React/TypeScript/Tauri/Rust/WebView2 hacia API FastAPI por HTTPS y proxy inverso, con MariaDB privada. Desarrollo y staging aislados pertenecen al mismo producto. Conserva identidad de instalación comercial.
- TypeScript estricto, lint y formato de los archivos tocados. Conserva foco, teclado, movimiento reducido, ambos temas y contraste WCAG AA. Evita rediseños amplios sin justificación.
- La autorización vive en el servidor. Conserva TLS, CSP y capacidades Tauri mínimas. No registres secretos ni datos empresariales en Git, fixtures, logs o evidencias públicas. Consulta [SECURITY.md](SECURITY.md).
- Conserva D-01, H09 y los importes y bytes históricos de documentos emitidos. Usa Decimal y representaciones exactas, escalas aprobadas y ROUND_HALF_UP. No inventes tasas ni redondees costos intermedios.
- Versiona cambios de esquema, prueba en MariaDB aislada y acredita respaldo, restauración y rollback. No uses producción para ensayos ni elimines esquemas sin autorización exacta.
- Aplica pruebas de dominio, integración, regresión y aceptación según el riesgo. Distingue mocks, SQLite, MariaDB, navegador y Tauri nativo. Compilar no acredita funcionamiento. Usa los comandos de los workflows y manuales del componente.

## Fuentes por tarea

| Tema | Fuente principal |
|---|---|
| Producto, alcance y mínimo académico | [Especificación maestra](ESPECIFICACION-MAESTRA.md) |
| Requisitos, evidencia y aceptación | [Matriz](REQUIREMENTS-MATRIX.md) |
| Ejecución, continuidad e incidencias | [Tareas](TASKS.md), [Progreso](PROGRESS.md), [Problemas](KNOWN-ISSUES.md) |
| Arquitectura y contrato | [Decisiones](DECISIONS.md), [API](API-CONTRACT.md) |
| Datos y recuperación | [Esquema](DATABASE-SCHEMA.md), [Migraciones](MIGRATIONS.md), [Restauración](RESTORE-RUNBOOK.md) |
| Operación y distribución | [Puesta en marcha](PUESTA-EN-MARCHA.md), [Seguridad](SECURITY.md) |
| Ejecución local y suites | [Backend](backend/README.md), [Desktop](desktop/README.md), [CI](.github/workflows/) |

Ante un conflicto, las instrucciones operativas vigentes están aquí y los requisitos vigentes en la especificación. Los registros fechados conservan valor histórico. Verifica el código y los resultados actuales antes de usar una nota histórica como evidencia.

Ejecuta `node tools/check-governance.mjs` al actualizar la matriz o el tablero. CI comprueba identificadores, estados, referencias de requisitos y enlaces de inicio. La validez técnica de cada evidencia se revisa en el PR.
