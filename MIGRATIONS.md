# Esquema e instalación de RC5

## 018 · Precio de venta con IVA

Para instalaciones de esquema 6, verificar que estén instaladas las migraciones 001–017 aplicables y ejecutar `database/018_budget_sale_pricing.sql` con la cuenta de mantenimiento del esquema SEFEL. El servidor comprueba las tres columnas antes de arrancar. En una instalación vacía, `schema_v6_clean.sql` ya las incluye. La migración es aditiva y puede repetirse. Las cotizaciones anteriores conservan sus importes, validez, estados y PDF. Los tres campos quedan inicialmente nulos.

### Actualización para Codex VPS

1. Verificar el SHA-256 del ZIP, el manifiesto interno y el commit integrado. Confirmar compatibilidad con Python 3.13, dependencias fijadas por `backend/requirements.txt`, MariaDB 11.4 y esquema dedicado 6. Identificar las migraciones ya aplicadas y el servicio, proxy y base centrales vigentes.
2. Durante la ventana autorizada, bloquear escrituras y conservar el binario, configuración y estado de sesiones previos en almacenamiento privado. Generar respaldo nativo completo de la base con los disparadores, registrar su SHA-256 y verificar una restauración aislada antes de tocar el esquema operativo. Confirmar PDF histórico, definidores, claves foráneas y propietario en el clon.
3. Aplicar 018 únicamente al esquema SEFEL. Confirmar que las tres columnas `sale_*` son `VARCHAR(1000)` anulables y que las huellas de los PDF anteriores coinciden. Arrancar el nuevo backend con la misma configuración y endpoint HTTPS. Probar `/health`, autenticación, `client_capabilities`, una consulta de presupuesto y los permisos de Terreno. Coordinar la homologación con Windows y Android antes de reabrir escrituras.

### Reversión

Si falla la comprobación, cerrar escrituras y guardar una copia nativa del estado posterior al intento. Antes de habilitar el backend anterior, verificar que todos los presupuestos emitidos con `sale_pricing_snapshot` tengan su PDF en `customer_documents`. Si falta alguno, generarlo con un backend compatible con 018 o mantener el servicio en mantenimiento hasta recuperarlo. El backend anterior puede servir los PDF archivados.

Volver al backend y configuración anteriores, conservar las columnas y dejar la edición comercial nueva deshabilitada hasta restablecer la versión compatible. Durante la reversión, usar respaldos nativos. La exportación lógica de un backend previo puede rechazar el esquema ampliado. Si se necesita recuperar la base, ensayar primero la copia previa en un esquema aislado, comparar el estado posterior y conciliar las escrituras producidas desde el cambio antes de sustituir datos. El retorno a producción requiere la validación del responsable de despliegue.

## Orden del bloque financiero consolidado

En un esquema 6 existente, aplicar las migraciones pendientes 007, 008 y 011 en ese orden antes de poner en servicio este backend. Las migraciones ya instaladas conservan sus números y datos. Ensayar la actualización y la recuperación antes del cambio de binario.

La migración 009 va con el flujo de revisión de gastos de Terreno y su aprobación desde el cliente. Su incorporación depende de la coordinación documentada en el PR #63.

## Historial referencial en una instalación existente de esquema 6

El comparador integrado en el PR #34 crea su tabla al provisionar un esquema vacío. Para una instalación anterior, aplicar `database/003_price_reference_history.sql` con la cuenta de mantenimiento sobre un clon aislado antes de habilitar el nuevo backend. En caso de éxito, A define y aprueba por separado la ventana y el procedimiento comercial. La operación es aditiva, no cambia el marcador de esquema y no recalcula recursos, APU ni emitidos.

1. Confirmar esquema 6 y verificar el respaldo de origen. Seleccionar explícitamente un esquema aislado con `resources` y las migraciones anteriores.
2. Aplicar el SQL y comprobar en `information_schema` que existe la tabla y que `resource_id` referencia `resources(id)`. Si la tabla ya existía, verificar la forma antes de aceptar el resultado de `IF NOT EXISTS`.
3. Comprobar altas y lecturas locales con muestras controladas, verificar catálogo y presupuestos históricos, y ensayar respaldo y restauración que incluyan el historial.
4. Si se revierte la aplicación, conservar la tabla y su contenido. Mientras opere una versión anterior, respaldar también de forma nativa para conservar el historial, ya que el exportador anterior puede omitir una tabla que no conoce.

En MariaDB 11.4.13 aislada se ensayó una estructura de esquema 6 sin la tabla del comparador. Se aplicó la migración dos veces, se auditó el catálogo y el emitido, y se recuperó la referencia registrada al restaurar una copia lógica en otro esquema.

## 004 · Historial de observaciones de proyectos

En un esquema 6 existente, aplicar `database/004_project_log.sql` antes de habilitar el servicio de bitácora. La migración añade una tabla, un índice para paginar por proyecto y dos disparadores que impiden actualizar o eliminar observaciones. Los esquemas nuevos reciben los mismos objetos al crear el destino desde SQLite. Una base SQLite existente recibe los objetos al abrirse con la nueva versión.

Antes de aplicar la migración, verificar los respaldos en una instancia aislada. Después de migrar, confirmar `SHOW CREATE TABLE project_log_entries` y revisar en `information_schema.TRIGGERS` los dos disparadores y sus definidores. Al restaurar un respaldo nativo en otra instancia, los definidores deben existir con los permisos necesarios y su autenticación permanecer bloqueada. Comprobar la lectura del historial, el rechazo a actualizar y borrar, y las huellas de los datos de proyectos y presupuestos.

El DDL se puede volver a ejecutar en el mismo esquema dedicado. Para revertir el servicio, volver a la versión anterior de la aplicación conservando la tabla, sus disparadores y sus filas. Mantener un respaldo nativo si se cambia de binario durante la transición, de modo que el historial quede incluido en la recuperación.

## 010 · Documentos privados asociados a una obra

Aplicar `database/010_project_documents.sql` junto con la migración 005 antes de desplegar el backend de adjuntos. Añade las tablas de documentos de obra y segmentos, con referencia al proyecto, control de tamaño y huella SHA-256. El DDL puede repetirse y los comprobantes de gasto conservan su estructura y contenido.

Ensayar la restauración de un documento de obra y un comprobante del mismo proyecto en otra instancia MariaDB. Comparar bytes y metadatos, y verificar la autorización del usuario asignado tras restaurar. Para revertir la aplicación, conservar las tablas y respaldos. Las versiones anteriores a esta migración pueden omitir documentos de obra en sus exportaciones lógicas, por lo que la recuperación debe incluir un respaldo nativo del esquema completo.

## 005 · Comprobantes privados de gastos

Aplicar `database/005_expense_receipts.sql` al esquema 6 existente antes de activar el almacenamiento de comprobantes. Añade las tablas de metadatos y segmentos del archivo, con referencia al gasto, tipo y huella SHA-256. El DDL puede repetirse. Las instalaciones nuevas crean la misma estructura al migrar desde SQLite, que incorpora ambas tablas al abrirse con la versión nueva.

Los comprobantes se guardan en segmentos de hasta 256 KiB en una transacción. Ensayar el volcado y la restauración en otra instancia antes de habilitar la carga. Verificar por proyecto que el comprobante restaurado conserva sus bytes y que los costos históricos coinciden. La reversión de la aplicación conserva las tablas y sus datos. Mantener el respaldo nativo para conservar archivos al usar binarios anteriores a la migración.

## 006 · Historial de revisiones de presupuestos

Aplicar `database/006_budget_revisions.sql` al esquema 6 existente antes de desplegar este backend. La migración añade una tabla de vínculos entre original, presupuesto padre y revisión, un índice de historial y dos disparadores que preservan cada vínculo. Los presupuestos previos no necesitan reescritura. SQLite incorpora la tabla al abrir y los destinos nuevos la reciben en la migración desde SQLite.

Ensayar la migración repetida y la restauración en dos instancias aisladas. Verificar historial, montos exactos, bytes de los PDF y existencia y permisos de los definidores de los disparadores. Para revertir, conservar la tabla y el respaldo nativo. Si ya se crearon revisiones, coordinar el retorno de versión antes de volver a habilitar el registro de envíos, de modo que el cliente siga aplicando la regla de un proyecto por familia.

## 007 · Comparación manual e historial de costos

Aplicar `database/007_supplier_pricing.sql` al esquema 6 existente antes de desplegar este backend. Agrega las tablas de ofertas manuales e historial de precios, con índices por recurso y disparadores que preservan sus registros. El cambio pasa a registrar las ediciones de precio y unidad mediante la edición habitual del catálogo. Los presupuestos y precios existentes se conservan. Las instalaciones SQLite incorporan las tablas al abrir y los destinos MariaDB nuevos las reciben al importar.

El DDL admite una segunda ejecución en la misma base. Ensayar antes del despliegue la repetición de la migración y la restauración con una oferta aplicada, una edición manual y un PDF emitido. Verificar los definidores de los disparadores. Para revertir la aplicación, mantener las tablas y el respaldo nativo que conserva las ofertas y el historial.

## 008 · Vigencia de cotizaciones emitidas

Aplicar `database/008_quote_validity.sql` al esquema 6 existente antes de desplegar este backend. Añade el ajuste de plazo y el registro inmutable del período confirmado de cada emisión, con índice por fecha de vencimiento. La migración no rellena plazos en documentos previos. En SQLite las tablas se crean al abrir y en MariaDB nuevo se crean durante la importación.

Ensayar la migración repetida y la restauración en otra instancia. Verificar el ajuste actual, el plazo guardado en cada cotización, los dos disparadores y los bytes de los PDF emitidos. Para revertir el servicio, conservar las tablas y exportar un respaldo nativo. Conservar también el binario compatible con la vigencia para poder regenerar un PDF cuyo ejemplar todavía no se haya guardado.

## 009 · Revisión de gastos de Terreno

Aplicar `database/009_expense_reviews.sql` al esquema 6 existente antes de desplegar el backend de revisión. Ejecutar el archivo con un cliente MariaDB que interprete `DELIMITER`. Añade la tabla de revisión y dos disparadores de protección. Las cifras históricas se conservan y la migración no atribuye revisiones retrospectivas. SQLite añade la tabla al abrirse y las instalaciones MariaDB nuevas la reciben durante la importación.

Ensayar la aplicación repetida y una restauración en otra instancia MariaDB. Verificar la conservación de gastos pendientes, decisiones, costo real, saldo de compromisos y definidores de los disparadores. Tras crear pendientes, volver a un backend anterior requiere una revisión previa de datos. Las versiones anteriores pueden contar esas filas como costo real. Conservar las tablas y un respaldo completo para que los estados puedan recuperarse.

## 011 · Confirmaciones de altas financieras

Aplicar `database/011_financial_idempotency.sql` al esquema 6 existente antes de habilitar los reintentos con clave. Añade una tabla con alcance por cuenta y operación, huellas de solicitud y clave, y el identificador del resultado. El DDL es aditivo y puede repetirse. Los datos históricos se conservan.

Ensayar recuperación de la misma confirmación en otra instancia sin duplicar filas ni importes. Antes de volver a un backend anterior, suspender los reenvíos automáticos que dependan de la clave y conservar un respaldo nativo con la tabla de resultados. La política de retención se acuerda en el issue #64.

## Criterio para el próximo despliegue

`migrate` y `provision` requieren rutas nuevas para sus salidas. Una colisión se detecta antes de crear tablas o bases. Las copias previas de SQLite se crean con nombres exclusivos aun cuando se migre más de una vez en el mismo segundo. El inicializador de desarrollo conserva un informe por esquema en `backend/runtime/`.

Para `upgrade --report`, elegir una ruta nueva o reutilizar un informe de actualización verificado de la misma base. El actualizador reserva la salida antes de crear la copia previa y las tablas. Si falla la escritura de un reemplazo, se conserva el informe anterior.

Esta estabilización no añade tablas/columnas ni modifica emitidos. Si A acredita esquema 6 compatible, no se necesita migración 6→5 para aplicar el cambio de aplicación. No ejecutar rollback porque exista el comando. Si el inventario muestra esquema 5 u otro backend, acordar una transición específica; no suponer RC5 en la VPS.

Reversión histórica representativa: **bloqueada por A / infraestructura** hasta recibir versión exacta de backend/esquema, DDL sanitizado, índices, restricciones, triggers e historial de migraciones. No se requieren credenciales, acceso remoto ni datos reales. El ensayo sintético prueba el mecanismo, no la instalación real. Véanse RESTORE-RUNBOOK.md y REQUIREMENTS-MATRIX.md.

La fuente canónica para el esquema 6 es `schema_from_sqlite` y `protection_triggers` en `backend/src/maria_store.py`, con las tablas de `core.py` y `academic_features.py`. `backend/schema/` documenta el DDL derivado. `database/schema_v6_clean.sql` es una referencia histórica RC2. Para importarla se selecciona explícitamente un esquema vacío. Carece de selección automática de una base operativa.

El informe actualizado de `upgrade` incluye el destino y las huellas de las tablas originales y nuevas. La reversión comprueba ambos grupos para evitar dejar fuera cambios posteriores. Los informes históricos sin estas huellas requieren revisión y recuperación mediante respaldo. La reversión cambia la marca de esquema y conserva las tablas físicas añadidas. El ensayo con fixture sintético reconstruye el esquema 5 a partir de las tablas previas a la extensión académica. La equivalencia con la base histórica de la VPS queda pendiente de una copia sanitizada.

## 012 · Costo unitario exacto en `budget_lines`

Las instalaciones nuevas reciben `chk_budget_lines_unit_price_exact` desde el generador. Para un esquema 6 existente, aplicar `database/012_budget_unit_price_exact.sql` con el cliente MariaDB sobre una copia aislada y respaldada. La migración reconoce la expresión anterior con independencia del nombre autogenerado y cambia la restricción en un solo `ALTER TABLE`. Es repetible y requiere el esquema esperado. Las columnas, los importes almacenados, los disparadores y la versión 6 se conservan.

Verificar un emitido anterior antes y después de la aplicación. Crear y emitir una partida con costo compuesto de ensayo, cotejar los importes exactos y comprobar los PDF de ambos emitidos tras restaurar una copia. El reemplazo de la restricción es compatible con una reversión de la aplicación. Para una reversión de datos, preservar el respaldo previo y coordinar la conciliación de escrituras posteriores con A. La restricción anterior puede rechazar costos ya almacenados por la versión corregida.

Instalación limpia local desde la raíz, después de crear una base vacía `sefel_dev_*` en una instancia MariaDB de loopback. Establecer `SEFEL_DB_HOST`, `SEFEL_DB_PORT`, `SEFEL_DB_NAME`, `SEFEL_DB_USER`, `SEFEL_DB_PASSWORD`, `SEFEL_ADMIN_NAME` y `SEFEL_ADMIN_PASSWORD` fuera de Git. Usar una contraseña de ensayo generada. El proceso crea el esquema y el primer administrador sin cargar DEMO.

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend/requirements-test.txt
.\.venv\Scripts\python.exe desktop/start_backend.py init
.\.venv\Scripts\python.exe desktop/start_backend.py serve
```

`server_main.py upgrade` corresponde exclusivamente a la actualización histórica de 5 a 6. Su `--rollback-report` requiere el informe original y verifica las huellas y el inventario de las tablas vigentes. Si el inventario difiere, conservar la base en esquema 6 y revisar las migraciones posteriores antes de continuar. En esta fase se comprobó restauración a una base nueva. Una reversión del actualizador histórico requiere un fixture representativo del esquema 5 y un ensayo propio. Esta fase cambia validaciones y controles de aplicación, sin migración de columnas ni conversión a DECIMAL. Se conserva almacenamiento decimal en texto con validación de dominio y restricciones del esquema. Si falla una importación, conservar el diagnóstico y la copia previa que se haya completado. Repetir en otro destino vacío tras corregir la causa. MariaDB ejecuta DDL con confirmaciones implícitas. La marca de esquema por sí sola no acredita que una migración terminó.

## 016 · Presupuestos adicionales de proyectos

Aplicar `database/016_project_budget_links.sql` después de las migraciones anteriores, únicamente tras respaldo verificable. Agrega asociaciones informativas; el presupuesto base, sus costos, avances y documentos emitidos no cambian. Un presupuesto adicional no puede ser base ni pertenecer a más de un proyecto. El servicio actualizado requiere esta tabla también para validar respaldos. Restaurar en una instancia aislada para verificar relaciones y PDF antes de actualizar producción. Para revertir, restaurar la instalación previa y su respaldo: eliminar la tabla perdería asociaciones creadas después de la migración.

## 017 · Proyecto sin presupuesto

El servidor en modo MariaDB comprueba antes de abrir HTTP que existen la tabla de asociaciones y las tres columnas de datos de proyecto. Esta comprobación detecta una parte del esquema faltante; no acredita que las migraciones 016 y 017 hayan terminado ni verifica sus índices, claves foráneas o restricciones. Aplica ambas migraciones en orden antes de iniciar este candidato.

Después de migrar, inspecciona en la base de destino, con un usuario autorizado y sin modificar datos, `SHOW CREATE TABLE project_budget_links` y `SHOW CREATE TABLE projects`. Compara sus resultados con los archivos 016 y 017: verifica la clave primaria, la unicidad por presupuesto y ambas claves foráneas de la tabla de asociaciones; verifica también que `projects.budget_id` admite NULL, que existen las columnas nuevas, la clave foránea del cliente y la restricción `project_state_v17` con los seis estados previstos. Conserva el resultado sin datos privados junto con la evidencia de la restauración. Si falta una etapa o la ejecución anterior es incierta, detén la actualización y revisa el estado y el respaldo antes de cualquier acción: la migración 017 contiene DDL con confirmación implícita y no debe repetirse a ciegas.

Aplicar `database/017_projects_without_budget.sql` tras 016 y después de verificar un respaldo recuperable. El presupuesto base puede ser nulo y se conservan el nombre y cliente opcional; un proyecto nuevo queda en `Sin presupuesto`. La asignación explícita de un presupuesto cambia el estado a `En elaboración`, sin modificar el presupuesto ni documentos. El estado comercial solo avanza al registrar el envío de un presupuesto emitido. La restauración de snapshots SQLite históricos valida primero el esquema y referencias, migra una copia temporal y conserva intacto el archivo de origen. Para rollback restaurar el respaldo previo y la aplicación anterior; la versión antigua no entiende los proyectos sin presupuesto ni los nuevos estados y se perderían cambios posteriores a ese respaldo. MariaDB confirma DDL implícitamente: comprobar cada etapa y restaurar en un entorno aislado si falla.

## 013 · Códigos de restablecimiento de trabajadores

Aplicar `database/013_worker_password_resets.sql` en el esquema MariaDB 6 después de `001_worker_identity.sql` y antes de habilitar el flujo de recuperación. El SQL crea `worker_password_resets` con una clave foránea a `worker_enrollment(id)`. Verificar la tabla y sus restricciones en el destino, también al repetir `CREATE TABLE IF NOT EXISTS`.

Después de una restauración lógica, volver a aplicar 013 en el esquema recuperado antes de habilitar el endpoint. La copia lógica excluye la tabla de códigos y el administrador autorizado emite un código nuevo. `PasswordRecoveryTests.test_logical_restore_excludes_pending_codes` comprueba la instalación, la reaplicación con un código vigente, el canje único y la revocación de sesiones anteriores. Para revertir la aplicación, conservar la tabla y coordinar la recuperación comercial mediante [RESTORE-RUNBOOK.md](RESTORE-RUNBOOK.md).

## Migración 014 · Cuenta autora de la bitácora

Aplicar `database/014_project_log_author_account.sql` sobre el esquema 6 después de 004 y antes de iniciar el backend actualizado. El DDL agrega una columna nullable y puede ejecutarse dos veces. Las observaciones anteriores conservan nombre, fecha y texto. La cuenta se guarda en las observaciones nuevas a partir de la sesión que las registra. El respaldo completo conserva ese dato. En la descarga empresarial se omite la cuenta y se conserva el nombre visible de la observación.

Abrir una base SQLite anterior añade la columna. La restauración lógica admite un SQLite previo a 014 y registra cuenta desconocida como `NULL`. Para revertir el binario, conservar la columna y usar el exportador actualizado o un respaldo nativo compatible con el esquema vigente. Antes de cualquier cambio comercial corresponde a A verificar el respaldo, la restauración y la ventana sobre su entorno autorizado.

## Candidato 015 · Avance físico

`database/015_project_progress.sql` agrega historial de mediciones y disparadores inmutables. Solo ensayado localmente: antes de producción requiere respaldo restaurado, compatibilidad cliente/API, permisos, verificación de disparadores y procedimiento de reversión. La tabla debe existir antes de iniciar el backend candidato. Las copias lógicas previas sin la tabla no se aceptan automáticamente. `backend/src/upgrade_progress_snapshot.py` prepara una copia nueva únicamente con una huella SHA-256 verificada independientemente, sin modificar ni sobrescribir el origen; valida el esquema completo y la integridad. El procedimiento se ensayó con datos sintéticos, pero requiere homologación con una copia real y almacenamiento protegido. No eliminar entradas ni la tabla para revertir un despliegue con datos.

## 019 · Tratamiento recordado de recursos

Aplicar `database/019_resource_tax_preferences.sql` después de 018, solo tras validar una restauración aislada y el respaldo anterior al cambio. Añade dos columnas opcionales a `resources`; NULL significa que no existe una decisión guardada y no implica que el IVA sea recuperable. No modifica partidas ni cotizaciones existentes. El servidor comprueba las columnas antes de abrir HTTP; las nuevas partidas guardan una copia del tratamiento disponible en ese momento. Al cambiar una clasificación se recuerda para futuras partidas, sin modificar documentos emitidos ni otros borradores existentes.

Antes de desplegar, ensayar la migración y su repetición en una restauración aislada de MariaDB, verificar datos y respaldos, probar recursos con y sin tratamiento, recalcular cotizaciones y comparar PDF emitidos. Conservar el binario previo y un respaldo externo restaurable. La reversión del ejecutable no revierte DDL ni escrituras posteriores; evaluar la recuperación de datos antes de intervenir.
