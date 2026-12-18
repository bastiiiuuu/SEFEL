# SEFEL · Instrucciones permanentes

## Inicio de sesión de trabajo

1. Lee este archivo y el encargo vigente. Identifica tu rol técnico A o B antes de editar. El propietario conserva la responsabilidad final del proyecto.
2. Comprueba `git status -sb`, rama y cambios locales. Ejecuta `git fetch origin` y compara con `origin/main` sin sobrescribir trabajo existente.
3. Lee [TASKS.md](TASKS.md), el último bloque de [PROGRESS.md](PROGRESS.md) y [KNOWN-ISSUES.md](KNOWN-ISSUES.md). Consulta los requisitos y la evidencia de la tarea.
4. Selecciona la tarea ejecutable de mayor prioridad de tu rol. Registra la rama, las áreas que editarás y el siguiente paso antes de trabajar.

## Responsable y alcance vigentes

El propietario conserva la responsabilidad final de SEFEL y autoriza las intervenciones en producción. La ejecución técnica se reparte entre dos desarrolladores.

- A · Bastián. Frontend, diseño, React, TypeScript, Tauri, Rust y WebView2. Integración, VPS, infraestructura, despliegue, instaladores, actualizaciones, distribución y homologación comercial.
- B · Richard. Backend, Python, FastAPI, MariaDB, migraciones, seguridad del servidor, reglas de negocio, precisión económica, concurrencia, integridad financiera, respaldos, restauración y pruebas de backend.

Se preservan IDs, avances, atribuciones y evidencias. Cada desarrollador usa su copia y rama. Si ambos necesitan editar los mismos archivos, acuerdan en GitHub el orden y el responsable de cada cambio. Las dependencias y cambios compartidos se acuerdan en GitHub y en [API-CONTRACT.md](API-CONTRACT.md).

Los ensayos de backend y restauración usan entornos aislados y datos sintéticos. La VPS y producción solo se intervienen con autorización específica; no se inspeccionan ni modifican servicios ajenos. Las credenciales, configuraciones privadas y datos empresariales quedan fuera del repositorio y de las evidencias públicas. Los cambios compartidos se documentan en el contrato API.

## Ciclo y control de cambios

- Inspecciona, identifica, reproduce, implementa, prueba, corrige, verifica, registra, crea commit y continúa con la siguiente tarea disponible. Ante un bloqueo registra qué se intentó, comprobaciones, dependencia, responsable, riesgo, procedimiento y trabajo independiente.
- Parte de main actualizado en una rama por tarea. Conserva autoría y contribuciones. Integra mediante PR con requisitos, cambios, pruebas y resultados, riesgos, dependencias, compatibilidad, migración y reversión. Respeta la protección vigente y las comprobaciones obligatorias. No escribas directamente en main, no hagas force push y no cambies permisos sin autorización.
- Después de cada push, consulta los PR abiertos a cargo del proyecto y el estado de los controles obligatorios para el SHA vigente. Sigue las ejecuciones activas mientras avanzas con tareas independientes. Si un control falla, revisa el registro, reproduce la causa, corrige en la rama del PR y vuelve a verificar. Si una dependencia externa impide corregir, registra responsable, causa y siguiente acción. Una prueba omitida por un fallo anterior queda pendiente. Integra solo después de que los controles obligatorios del SHA vigente y la revisión aplicable estén aprobados.
- Coordina cambios en los workflows mediante GitHub y una sola rama de CI. Actualiza cada PR desde main cuando le corresponda integrar o necesite un cambio de base. Evita sincronizar todas las ramas tras cada merge. Las suites completas se ejecutan en PR hacia main, push a main y bajo ejecución manual. El escaneo de secretos conserva también la cobertura de pushes de ramas y etiquetas. Los nuevos commits de un PR sustituyen sus ejecuciones obsoletas. Las ejecuciones manuales y los commits de main conservan su validación independiente.
- Antes de cerrar, comprueba criterios, reglas de negocio, controles, pruebas y regresiones. Registra fecha, rol, requisito, causa, corrección, archivos, commit, entorno, resultado esperado y obtenido, evidencia y límites. Actualiza TASKS y PROGRESS con rama, último commit, pendientes y próxima acción. Actualiza DECISIONS para cambios técnicos y KNOWN-ISSUES para incidencias reproducibles.
- Continúa mientras haya trabajo autorizado ejecutable. Cierra la sesión por trabajo disponible completado, límite de ejecución o recursos, ausencia de autorización o recursos, riesgo fuera del alcance u orden expresa. La homologación comercial pendiente debe quedar visible.

### Entrega de bloques funcionales

- El equipo trabaja en ramas de desarrollo y conserva avances mediante commits locales coherentes. Agrupa cambios relacionados y abre el PR cuando el bloque esté terminado y estable.
- Antes de abrirlo, ejecuta las pruebas locales pertinentes, corrige los fallos y verifica contrato del backend, seguridad, integridad y regresiones. Sincroniza con main al preparar la integración y vuelve a comprobar los cambios que afecte esa sincronización.
- Mantén un solo PR activo para los cambios propios. Si una dependencia técnica exige otro, regístrala en TASKS.md. Tras publicar, comprueba los controles obligatorios del SHA vigente e integra cuando estén aprobados y la integración esté autorizada. Durante CI, avanza en tareas locales independientes. Consulta los resultados al cambiar de estado e inspecciona los registros cuando haya fallos.
- A y B revisan en GitHub los cambios del otro antes de integrar. Registra qué SHA se revisó y sus pruebas. La autorrevisión complementa los controles. Respeta las protecciones, aprobaciones y solicitudes de cambio. Si la revisión está pendiente, continúa con trabajo independiente.

### Eficiencia y comunicación

- Prioriza la implementación y las pruebas. Busca antes de leer y consulta únicamente los fragmentos pertinentes. Filtra los registros a errores y señales útiles. Supervisa compilaciones y pruebas con scripts de sondeo acotado y consulta GitHub cuando haya una decisión de integración o un resultado que atender.
- Comunica tareas terminadas, bloqueos reales o autorizaciones indispensables. Limita cada avance a 50 palabras salvo problemas críticos. Evita anunciar comprobaciones individuales, narrar el proceso o repetir resultados.
- Registra la evidencia técnica en los archivos de seguimiento. Conserva la calidad del código, la cobertura de pruebas y los controles de seguridad.

## Reglas técnicas

- Un único producto SEFEL. Cliente Windows React/TypeScript/Tauri/Rust/WebView2 hacia API FastAPI por HTTPS y proxy inverso, con MariaDB privada. Desarrollo y staging aislados pertenecen al mismo producto. Conserva identidad de instalación comercial.
- La distribución oficial mantiene una sola release pública vigente, llamada SEFEL, y un solo instalador para usuarios: SEFEL-Setup.exe. Publicar únicamente después de verificar cliente, backend, instalación, actualización y reversión; conservar en privado los artefactos necesarios para recuperar la versión anterior. Preservar etiquetas e historial Git.
- Mantener una sola instalación operativa, un backend SEFEL activo, una base central y un endpoint HTTPS oficial. Los entornos aislados son temporales y se usan solo para pruebas. Retirar versiones, accesos y servicios redundantes solo después de comprobar su sustitución, dependencias y recuperación; conservar datos, propietario, respaldos y servicios ajenos.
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
