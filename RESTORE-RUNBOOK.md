# Respaldo y restauración

## Disparadores con referencias explícitas al esquema

Un volcado MariaDB puede conservar el nombre original del esquema dentro de `CREATE TRIGGER`. Importarlo seleccionando otro esquema en la misma instancia no garantiza aislamiento: el disparador puede apuntar al origen o fallar con error 1359 por un nombre ya existente. Inspeccionar las definiciones, referencias entre esquemas y atributos `DEFINER` antes de importar; no sustituir texto ciegamente ni eliminar disparadores.

Para el ensayo preferir una **instancia MariaDB independiente**, limitada a loopback, sin conexión a producción, y restaurar allí un esquema vacío con el mismo nombre del origen cuando las definiciones lo requieran. Confirmar inequívocamente host, puerto, instancia y destino antes de crear o importar. Preparar en esa instancia los definidores y permisos mínimos que hagan falta; no reutilizar credenciales comerciales ni conceder acceso externo. No sobrescribir, borrar ni alterar el esquema comercial para realizar el ensayo.

Después de importar, comparar tablas, conteos, índices, claves, restricciones, vistas, rutinas, eventos, definiciones y cantidad de disparadores con el origen; comprobar integridad referencial y ejecutar operaciones que activen cada regla pertinente. Verificar también autenticación, presupuestos históricos y bytes de PDF y adjuntos. Registrar huella y resultado sin publicar los datos. Si falta una dependencia o un definidor, detener el ensayo y corregirlo en la instancia aislada, manteniendo el origen intacto.

El 16-12-2026 se probó con MariaDB 11.4 y datos sintéticos un disparador con esquema calificado: restaurar bajo otro nombre en la misma instancia produjo error 1359; restaurar el mismo nombre en otra instancia aislada conservó bytes del documento y permitió ejecutar el disparador. El ensayo también excluyó datos de códigos temporales mediante `--ignore-table-data`, opción presente en MariaDB 11.4.14. Es una demostración del mecanismo, no una restauración del respaldo comercial ni una garantía para sus `DEFINER`, permisos u otros objetos.

## Lista para una futura intervención autorizada de A

- Identificar commit/backend real, Python, dependencias resueltas, MariaDB, esquema, proxy, servicio y configuración sanitizada; conservar artefacto y configuración anteriores.
- Autorizar ventana, impedir escrituras durante copia/cambio y definir responsables y criterios para abortar.
- Generar respaldo empresarial SQLite (sin identidades) y snapshot completo de dominio; verificar SHA-256, integridad y claves foráneas. Guardar en almacenamiento privado independiente.
- Respaldar infraestructura por separado: MariaDB nativa con triggers, rutinas/eventos si existen, usuarios/grants, configuración, certificados y servicio. El snapshot SQLite NO es un dump nativo ni conserva todo el servidor. Comandos y recuperación PITR dependen del inventario, binlogs y ensayo de A.
- Restaurar en destino aislado vacío; verificar usuarios/roles, login, conteos, totales congelados y bytes/SHA-256 del PDF. El respaldo empresarial solo no restaura cuentas.
- Conservar entorno Python/configuración anterior. Rollback de aplicación: detener nueva versión y recuperar artefacto/configuración anterior compatible; no degradar esquema 6 automáticamente.
- Restaurar datos solo con autorización y plan para escrituras posteriores al respaldo. Preferir una base nueva validada. Revocar las sesiones del estado de la API antes de conectar el backend a la base recuperada.
- Después: health/versión, TLS, los tres perfiles, permisos, DEMO 403, códigos, H09, emitidos/PDF y conciliación financiera. Registrar evidencias sanitizadas y aceptación de A/B.

Comandos de servicio/proxy y ejecución en producción: bloqueados por inventario y autorización de A. B no accedió a la VPS.

El monitor muestra el último archivo SQLite con una marca SHA-256 legible y vigente respecto de su fecha de modificación. Al copiar ambos archivos a otro almacenamiento, preservar las marcas de tiempo o copiar primero el SQLite y después su huella. Antes de usar la copia, cotejar el SHA-256 completo y ejecutar el ensayo de restauración.

- `backup` por RPC entrega el respaldo empresarial. Elimina usuarios, auditoría y confirmaciones de reintento antes de compactar y verificar integridad y claves foráneas. Conserva los gastos y compromisos. Las confirmaciones se conservan en el respaldo lógico completo. Está limitado a 20 MB. Sirve para datos empresariales, sin recuperación de identidad.
- `server_main.py backup` crea un snapshot SQLite completo de las tablas de negocio y autenticación y un archivo `.sha256`. Tratar ambos como material privado. Las sesiones temporales están en otra SQLite y no se restauran con el snapshot.
- Guardar el SQLite y su archivo `.sha256` juntos y con el mismo nombre base. `migrate` y `provision` verifican la huella cuando está presente y restauran desde una copia temporal de los bytes comprobados. Reservar espacio junto al origen para esa copia, además del respaldo previo habitual. Para una exportación anterior sin huella, comprobar el origen antes de restaurar.
- Las filas InnoDB se leen desde una única transacción de solo lectura con snapshot consistente. La copia escribe las filas de forma incremental y el cálculo de SHA-256 lee el archivo por bloques. Programar las migraciones de esquema en una ventana separada del respaldo.
- En esquema 6, el exportador exige que todas las tablas obligatorias sean visibles para la cuenta que realiza el respaldo. Si informa tablas faltantes, comprobar en una copia aislada que se apuntó al esquema correcto, que se aplicaron sus migraciones y que la identidad de respaldo tiene acceso autorizado. El intento fallido no deja un SQLite ni un SHA-256 para restaurar. Mantener el último respaldo comprobado. El snapshot previo a la migración histórica 5→6 conserva sus reglas de compatibilidad.
- Si el esquema 6 tiene tablas visibles más nuevas que el exportador, el respaldo lógico cancela el intento y las identifica. El formato omite las vistas, el marcador de versión y los códigos de recuperación pendientes. Cuando se revierte temporalmente a un binario anterior a una migración aditiva, conservar un respaldo nativo hasta volver a usar un exportador compatible con las tablas nuevas.
- El snapshot recupera el dominio SEFEL. Para recuperación completa de infraestructura, A debe respaldar por separado configuración de servicio y MariaDB, y evaluar un respaldo nativo cuando se necesite recuperación a un punto en el tiempo o conservación de objetos fuera de SEFEL.

Al usar `provision`, un rechazo del SQLite anterior a la creación del esquema permite corregir el origen y reintentar con el mismo nombre de destino. Si el fallo ocurrió después de crear el esquema, aislarlo para diagnóstico y verificar su estado antes de preparar un destino nuevo.

Para restaurar en un ensayo, preparar una MariaDB aislada con esquema de destino nuevo y vacío. Crear dos configuraciones privadas con destinos distintos. Sustituir las rutas de ejemplo por archivos privados fuera del repositorio.

El respaldo programado registra el evento de éxito después de verificar el SQLite y escribir su SHA-256. Si falla esa publicación, retira los archivos creados por el intento y conserva los que ya existían. Si falla el registro del evento después de publicar el par, el comando informa el error y la copia verificada queda disponible para restauración.

Elegir una ruta nueva para `--report`. El comando reserva el archivo antes de escribir en MariaDB y rechaza rutas ocupadas, incluso la del origen. Conserva junto al origen una copia con prefijo `-antes-mariadb-` y un sufijo exclusivo para el intento.

```powershell
python backend/src/server_main.py backup --config runtime/origen-privado.json --destination runtime/backups
Get-FileHash -Algorithm SHA256 -LiteralPath runtime/backups/RESPALDO.sqlite3
python backend/src/server_main.py migrate --source runtime/backups/RESPALDO.sqlite3 --config runtime/destino-privado.json --report runtime/restauracion.json
```

Comparar el hash con el `.sha256` antes de importar. La restauración lógica crea tablas e índices según el esquema vigente de SEFEL y coteja los datos con el SQLite de origen. Conservar la copia original para revisar cualquier índice o ajuste local. Revisar que las tablas del informe coincidan. Iniciar con una cuenta de ensayo y comparar número de registros, estado del emitido, cantidades, importes y SHA-256 del PDF recuperado. Ante una verificación fallida, aislar el destino incompleto y mantener el servicio en la base anterior. Un cambio de base operativa corresponde a A.

La importación lee las filas de origen y destino de forma incremental, resume cada binario por SHA-256 y longitud, y ordena las representaciones canónicas para cotejar el recuento y la huella por tabla. En el ensayo con adjuntos se comprobó además que el contenido descargado coincidiera byte por byte con el origen.

### Revocación de sesiones durante la recuperación

Con todas las instancias de la API detenidas, ejecutar el comando sobre cada archivo activo `--state` que vaya a utilizarse al arrancar. Mantener este archivo y la misma clave `--admin-totp-key` para conservar las inscripciones del segundo factor, los códigos de recuperación del segundo factor, los bloqueos de IP y la política de inactividad.

```powershell
python backend/tools/revoke_all_sessions.py --state runtime/estado-api.sqlite3
```

El JSON indica cuántas sesiones se revocaron. Volver a ejecutar el comando devuelve cero si el servicio sigue detenido y nadie ha iniciado sesión. Si falla, revisar el archivo antes de abrir el servicio. En el ensayo verificar un `401` con una sesión anterior y un ingreso nuevo con TOTP. Si se cambia nuevamente de base durante la reversión, repetir el procedimiento sobre el estado que usará la API para que las sesiones de la etapa intermedia también queden revocadas.

La regresión `MariaRecoverySessionRevocationTests` exporta un respaldo programado, lo restaura en otra base MariaDB aislada y reabre la API con el archivo de seguridad conservado. Comprueba que los tokens anteriores reciben 401, que un código de recuperación ya usado sigue consumido y que una sesión nueva con TOTP conserva la política de inactividad.

Los códigos temporales de restablecimiento de contraseña de trabajadores se guardan en MariaDB. La restauración lógica parte sin esos códigos y requiere reaplicar 013. Si un volcado nativo incluye `worker_password_resets`, A debe coordinar con B la invalidación de sus códigos en el destino recuperado antes de reabrir la API. Los administradores autorizados emiten códigos nuevos cuando corresponda.

Para preparar un volcado nativo de un esquema con 013 instalada, MariaDB 11.4.13 admite `--ignore-table-data=<esquema>.worker_password_resets`. En el ensayo sintético con `c8a29e5`, la tabla se restauró vacía con su clave foránea, se reaplicó 013 y se emitió un código nuevo. Se verificaron también 22 disparadores, el PDF emitido, su total y la bitácora. A debe validar esta opción con el ejecutable y el esquema del respaldo comercial antes de incorporarla a su tarea programada.

## Homologación comercial del árbol integrado

Antes de importar, `migrate` y `provision` cotejan el tamaño de la inserción codificada de cada PDF con `max_allowed_packet` del destino. Si un documento válido supera ese límite, preparar un destino autorizado con capacidad suficiente y repetir la restauración. El tamaño de archivo por sí solo no mide el paquete SQL.

El método de restauración SQLite verifica antes de crear tablas los subtotales congelados y el tamaño, la cabecera y la huella de cada PDF archivado. Los PDF archivados y las obras vinculadas requieren presupuestos emitidos. La auditoría y la restauración verifican el intervalo permitido de la configuración de vigencia. Ambas recalculan la fecha final con las reglas de emisión y comprueban que los períodos correspondan a presupuestos emitidos. Comprueba el nombre, la extensión, la cabecera del tipo declarado, la secuencia de fragmentos, el tamaño y el SHA-256 de cada comprobante y documento de proyecto. La auditoría y la restauración comparan el costo de catálogo aprobado y su proveedor con la oferta archivada y la unidad usada en la selección. La restauración concilia también cada confirmación de alta financiera con la cuenta, el proyecto y los datos originales del movimiento guardado. Verifica además la separación entre autor y revisor, los datos obligatorios de revisión y la compatibilidad con la anulación del gasto y el cierre de la obra. La restauración valida también que cada entrada de bitácora conserve un responsable visible, una fecha válida en UTC y una observación en el formato de alta. Los respaldos históricos pueden carecer de la cuenta del autor. Tras una importación aceptada, comprobar la apertura del PDF y los adjuntos restaurados y cotejar los importes con el respaldo original.

El candidato 64f85b6 corresponde al código del cliente y el servidor de main en 52e5495. La consulta /health informa 1.8.0-rc5 tanto en el servidor anterior como en el candidato. Identificar el binario mediante el manifiesto SHA-256, la ruta del servicio y su puerto antes de cambiar tráfico.

### Familias de presupuestos en la restauración lógica

Antes de crear tablas en MariaDB, comprobar que cada revisión tenga un padre emitido y la misma raíz que su padre. La copia admite un proyecto por familia. Si falla esta validación, conservar el origen para conciliar los vínculos antes de intentar otra restauración.

Ante el mensaje «El destino ya tiene otra restauración o provisión en curso», confirmar el estado de la primera operación antes de reintentar. Al cerrar la conexión se libera la reserva. Si la primera operación llegó a crear tablas, mantener el destino aislado y preparar un esquema nuevo y vacío después de revisar su informe.

### Restauración nativa

Un volcado puede conservar nombres de esquema explícitos dentro de disparadores u otros objetos. Importarlo con otro esquema seleccionado en la misma instancia no garantiza aislamiento: esos objetos pueden apuntar al esquema original. Restaurar el volcado en una instancia independiente sin TCP y con el nombre de esquema original; comprobar definidores, concesiones, objetos y funcionamiento antes de considerar recuperable la copia.

`tools/backup-native-mariadb.ps1` es una preparación local, no una tarea instalada. Exige configuración privada y destino con ACL restringida y propiedad de la cuenta ejecutora, MariaDB en loopback y esquema explícito; rechaza root para el esquema comercial y tablas visibles que no sean InnoDB. En MariaDB 11.4 exige concesiones directas sobre el esquema de `SELECT`, `SHOW VIEW`, `TRIGGER`, `EVENT` y `SHOW CREATE ROUTINE`; los privilegios heredados de roles o globales no sustituyen esta comprobación. Una reserva exclusiva impide ejecuciones simultáneas que compartan destino; el archivo de reserva permanece después de terminar y no indica por sí solo que haya un proceso activo. No ejecutar migraciones, DDL ni cambios de permisos concurrentemente con el volcado. La inspección de permisos y tablas no sustituye comprobar los objetos restaurados. El SHA-256 acredita la huella del archivo, no su integridad lógica ni su restaurabilidad. Antes de programarlo en la VPS se requiere autorización, cuenta de respaldo con permisos comprobados, prueba de restauración del esquema real, retención, copia externa protegida, monitoreo y procedimiento de reversión.

El informe de restauración comercial anterior contiene diez definidores ausentes aunque las tablas y los disparadores se importaron. En la instancia aislada, recrear la identidad local del definidor con inicio de sesión bloqueado y permisos SELECT y TRIGGER sobre budgets, budget_lines, customer_documents e issued_totals. Confirmar diez disparadores y cero definidores ausentes. Sobre un presupuesto emitido sintético comprobar el rechazo SQLSTATE 45000 y preservar el hash del PDF. Guardar el resultado y el SHA-256 del respaldo en almacenamiento privado.

Después de importar el volcado en `sefel_test_*` sobre `127.0.0.1`, ejecutar la comprobación de solo lectura con una configuración privada del operador de ensayo. Sustituir la cuenta de ejemplo por el definidor dedicado que debe conservar el volcado. La identidad de diagnóstico necesita visibilidad de `TRIGGERS`, `TABLE_PRIVILEGES`, el marcador `sefel_metadata` y el estado de bloqueo en `mysql.global_priv`.

```powershell
python backend/tools/check_native_restore.py --maria-config runtime/destino-privado.json --definer-user sefel_fixture_definer --definer-host localhost
```

El código `0` confirma los disparadores que define el backend del candidato, sus cuerpos, el definidor bloqueado y las concesiones directas de `SELECT` y `TRIGGER` sobre sus tablas. El candidato del 12 de diciembre de 2026 verifica 22 disparadores en diez tablas. Usa el inventario del candidato que se va a restaurar. El verificador acepta las dos formas oficiales de los disparadores de revisión, instaladas por la migración 006 o por el aprovisionamiento. El código `1` identifica controles incumplidos en JSON. El código `2` indica que la configuración, la conexión, el esquema o los permisos impidieron completar la comprobación. Después del `0`, ejecutar la prueba funcional con el emitido sintético y comparar el PDF recuperado.

El 30-11-2026 se comprobaron 136 pruebas sobre MariaDB 11.4. La suite incluyó migración, retroceso de esquema 5 a 6 con verificación de cambios e inmutabilidad. Un respaldo nativo sintético restauró diez disparadores y un PDF. Un segundo ensayo con definidor bloqueado rechazó la edición del presupuesto emitido con SQLSTATE 45000. El nuevo EXE del backend importó la base de ensayo y la API devolvió HTTP 200 para el catálogo autenticado. Falta volver a ejecutar la restauración del respaldo comercial en la VPS y verificar el cliente en otro computador.

El 12-12-2026 se ensayó un volcado nativo sintético de MariaDB 11.4.13 en dos instancias descartables de loopback con el mismo nombre de esquema. En el destino, el diagnóstico falló hasta recrear el definidor bloqueado con sus concesiones directas. Se verificaron 22 disparadores, inicio de sesión, PDF idéntico, total y bitácora conservados. MariaDB rechazó una edición del emitido con error 1644. Este ensayo acredita el candidato en laboratorio. La restauración del esquema comercial vigente sigue pendiente de homologación por A.

El candidato `40e2af1`, con 015 incorporada, restauró un segundo volcado sintético en MariaDB 11.4.13. El verificador comprobó 24 disparadores, incluidos los dos instalados desde el SQL de 015. El PDF emitido, el total, la bitácora y dos mediciones de avance coincidieron con el origen. MariaDB rechazó la actualización y el borrado de mediciones. La tabla de 013 se restauró vacía con su clave foránea y admitió una emisión nueva. La homologación del volcado comercial sigue en [#159](https://github.com/bastiiiuuu/SEFEL/issues/159).

### Cambio de tráfico y reversión

1. Confirmar que el candidato usa el esquema comercial ya migrado, el definidor existe y el respaldo comercial más reciente se restauró correctamente. Comparar las rutas, hashes, puertos y dependencias del servicio activo y del candidato.
2. Conservar una copia privada del proxy y mantener el servicio anterior listo durante la ventana. Probar el candidato por loopback con TOTP y un perfil de permisos limitados. Verificar instalación y HTTPS desde otro Windows con una cuenta autorizada.
3. Validar una copia del proxy que cambie solo el destino comercial. Recargar el proxy y confirmar HTTPS, autenticación, catálogo y permisos. No ensayar escrituras de negocio sobre la base comercial.
4. Si falla la validación, restaurar y validar la copia del proxy, recargar y comprobar que responde el servicio anterior. Mantener esquema y datos intactos mientras sean compatibles. Cualquier reversión de esquema requiere verificación de escrituras posteriores y un procedimiento aparte.

### Copias lógicas anteriores al avance físico · candidato 015

El importador rechaza por defecto una copia sin `project_progress_entries`; la ausencia podría indicar una copia incompleta. Para una copia antigua autocontenida, sin procesos que la estén modificando y cuya procedencia y SHA-256 fueron verificados independientemente, `backend/src/upgrade_progress_snapshot.py --source <copia.sqlite3> --destination <copia-nueva.sqlite3> --expected-sha256 <huella-verificada>` prepara otra copia sin sobrescribir el origen y valida su estructura e integridad. Rechaza WAL activo, huellas incorrectas y destinos existentes. Luego se restaura la nueva copia en MariaDB aislada, se verifican datos, disparadores y funcionamiento y se conserva el original. Solo se ha ensayado con datos sintéticos; no habilita por sí mismo una intervención comercial.
