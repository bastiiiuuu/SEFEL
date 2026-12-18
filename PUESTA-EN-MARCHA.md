# Puesta en marcha central

## Publicación

El remoto oficial es https://github.com/bastiiiuuu/SEFEL. El responsable único publica versiones oficiales tras la homologación autorizada. Usar el commit integrado aprobado, un único identificador comercial, manifiesto SHA-256 y evidencia de instalación nativa. Vincular la versión del cliente con el binario del backend, la API y las migraciones aplicadas. No usar la etiqueta de versión del endpoint como prueba de identidad del binario.

La distribución vigente contiene una sola release pública llamada SEFEL y un único instalador para usuarios, SEFEL-Setup.exe. Antes de sustituirla, comprobar el cliente, el backend, la instalación, la actualización y la recuperación; conservar los artefactos necesarios para revertir en almacenamiento privado. Mantener el historial y las etiquetas Git. Los entornos de prueba son temporales; no retirar instalaciones o servicios anteriores hasta verificar su reemplazo y sus dependencias. Preservar la base central, el propietario, los respaldos y los servicios ajenos.

## Sustitución de la base

1. Inventariar el host autorizado y su sistema operativo. Identificar el servicio SEFEL, el proxy, MariaDB, la ruta privada de configuración y el esquema exacto. Usar el nombre encontrado en el servicio, no una suposición.
2. Respaldar el esquema antiguo y la configuración en almacenamiento privado. Registrar hashes y restaurar en una instancia aislada. Conservar el respaldo según la retención acordada.
3. Crear un esquema dedicado vacío. Desde una consola privada, ejecutar `python backend/tools/initialize_owner.py --help` y usar su procedimiento. El propietario introduce nombre, RUT y contraseña. El usuario MariaDB de ejecución tiene permisos limitados a la base dedicada.
4. Instalar las dependencias del backend en un entorno virtual. Configurar el servicio para iniciar `backend/src/server_main.py serve` con los argumentos del entorno, `--automatic-codes`, un archivo privado de MariaDB y un archivo nuevo para las sesiones. Consultar `serve --help`. El proxy se conecta al listener local y publica HTTPS con un certificado válido.
5. Verificar el servicio, logs, `/health`, acceso del propietario y estado de la base nueva. En caso de fallo, restaurar la configuración previa y conservar el diagnóstico. La base nueva comienza con una cuenta. Los datos académicos pertenecen a un esquema y servicio separados.
6. Tras verificar el reemplazo, retirar la configuración y los accesos antiguos del servicio. Antes de eliminar la base anterior, pedir la confirmación del esquema exacto y comprobar otra vez la recuperación y la retención.

## Contención del repositorio anterior

El historial anterior incluye dos archivos SQLite históricos, uno de sesiones. Inventariar refs, releases y artefactos. Tras autorización, restringir acceso, preservar una copia privada y coordinar el saneamiento con B. Invalidar sesiones y revocar o rotar accesos confirmados en sus sistemas de origen. El saneamiento Git no sustituye esa rotación.

## Respaldo operativo

El respaldo lógico de `server_main.py backup` no sustituye un volcado nativo completo de MariaDB con disparadores y demás objetos. Para la preparación y las condiciones de autorización del respaldo comercial, seguir [Restauración nativa](RESTORE-RUNBOOK.md#restauración-nativa). Comprobar el esquema activo, las credenciales restringidas, el destino protegido, el disco y la salud HTTPS. Ensayar la recuperación en una instancia MariaDB independiente y aislada, con el nombre de esquema original: un esquema diferente en la misma instancia no aísla necesariamente las referencias cualificadas de los disparadores. Verificar objetos, registros, usuarios, presupuestos y PDF. La tarea nativa diaria instalada el 14-12-2026 tuvo una primera ejecución satisfactoria; siguen pendientes la copia externa, la retención y las alertas. No eliminar respaldos hasta acordar y verificar la política de retención.

## Entrega operativa de B a A

Registrar tarea, commit, alcance SEFEL, prerrequisitos, comandos, rutas privadas como marcadores, impacto, respaldo, restauración comprobada, reversión, criterios para abortar y comprobaciones posteriores. A verifica la identidad del servicio y el esquema en el host autorizado antes de ejecutar. B continúa sus tareas locales mientras espera el resultado sanitizado. No consultar otros servicios alojados en la VPS.

## Auditoría A-002 de solo lectura

El responsable autorizado ejecuta `tools/audit-sefel-vps.ps1` desde la consola autorizada de la VPS, con la política de ejecución vigente. Mantener el JSON en almacenamiento privado. El script sigue los upstreams locales declarados en el Caddyfile de SEFEL y solo describe binarios con rutas bajo su directorio. Resume ACL, presencia de credenciales, escucha, tareas, respaldos y errores sin imprimir secretos, contenido de registros ni datos empresariales.

- Confirmar terminación TLS y renovación por separado. Cotejar la fecha y el SAN observados desde el cliente, el mecanismo efectivo de renovación, su última ejecución y la fecha del certificado en uso. Si falla la renovación, identificar primero el método vigente y reproducirlo en un entorno autorizado. Para aplicar una corrección, guardar la configuración y los certificados actuales en almacenamiento restringido, validar el cambio, comprobar ambas rutas HTTPS y conservar cómo volver al par anterior mientras siga vigente. Nunca guardar una clave privada en Git.
- Verificar que solo Caddy publica HTTPS y que las API y MariaDB escuchan en loopback. Una sonda externa desde una red no prueba cobertura de firewall o IPv6. Antes de corregir una exposición, capturar solo las reglas aplicables a SEFEL y conservar la consola autorizada. Validar por separado el acceso administrativo, la API HTTPS y los listeners internos. Si falla una verificación, revertir exclusivamente las reglas o la configuración modificadas.
- En MariaDB, contrastar la identidad de ejecución configurada con los privilegios efectivos. Con la cuenta administrativa autorizada, consultar `INFORMATION_SCHEMA.SCHEMA_PRIVILEGES` y `TABLE_PRIVILEGES` filtradas por el GRANTEE exacto y el esquema SEFEL. Verificar ausencia de privilegios globales innecesarios mediante `USER_PRIVILEGES` para ese mismo GRANTEE. Conservar solo nombres de permisos en evidencia compartida. Preparar credenciales nuevas cuando corresponda, ensayar con las mínimas concesiones y conservar la configuración anterior de forma privada hasta validar o revertir.
- Comprobar si la tarea de respaldo apunta al esquema y destino vigentes. Un código de salida satisfactorio no acredita recuperación. Medir la edad del respaldo, verificar hash, ACL, retención y copia externa. Seguir [RESTORE-RUNBOOK.md](RESTORE-RUNBOOK.md) para ensayar restauración aislada cuando cuente con autorización.
- Verificar disponibilidad con una muestra fechada y registrar latencia, estado y errores agregados. Confirmar que hay monitoreo periódico antes de afirmar continuidad o cobertura. No consultar registros de servicios ajenos.

## Distribución y actualización firmada (A-001 y A-007)

La Release comercial que GitHub marca como última es `v2.0.0-131d11d`. El instalador local 31e8705 consultado con Authenticode figura sin firma. El cliente auditado carece de configuración Tauri para actualizar automáticamente. SHA-256 permite comprobar integridad del archivo distribuido, pero no sustituye firma del editor o autenticidad de las actualizaciones.

En staging, ensayar una actualización desde una versión anterior con el mismo identificador, una clave de firma de ensayo separada y una API compatible. Verificar que un artefacto alterado se rechaza antes de instalar, que una interrupción conserva la instalación utilizable y que los datos y ajustes sobreviven. Para producción, confirmar el canal de distribución y custodiar la clave fuera de Git. A autoriza la publicación y mantiene el instalador anterior verificable para reversión. La prueba cruzada en un segundo Windows sigue pendiente.

### Ensayo local del actualizador Windows

La opción Cargo `staging-updater` habilita el plugin de Tauri en el cliente de staging. El ensayo de instalación por usuario usa `cl.sefel.desktop.staging.a007` y el nombre `SEFEL Staging A007` en ambas versiones para preservar las instalaciones existentes.

1. Compilar dos versiones de staging con NSIS, la misma identidad de ensayo y la opción `staging-updater`. Usar una clave de ensayo almacenada fuera del repositorio. Configurar `bundle.createUpdaterArtifacts` y un manifiesto HTTPS de staging con la clave pública incorporada a ambos clientes.
2. Si el servidor es de loopback, proporcionar su CA de ensayo mediante `SEFEL_STAGING_UPDATER_CA_PEM` al compilar. El cliente verifica esa CA, exige HTTPS y rechaza redirecciones. Mantener la CA fuera del almacén de confianza de Windows.
3. Ejecutar `--staging-verify-update` desde la versión anterior. El código 3 indica que el manifiesto anuncia la versión vigente, 0 indica descarga y firma válidas, y 1 indica un fallo. Comparar el caso válido con una copia modificada que conserve la firma original.
4. Con el manifiesto válido, ejecutar `--staging-install-update` desde la instalación anterior. Verificar la versión en el ejecutable y en la entrada de desinstalación de Windows. Para revertir el ensayo, retirar la versión nueva y reinstalar la anterior desde la copia local verificada. Comprobar ambos registros de versión y conservar los resultados en la ficha privada.

La prueba local 2.0.0 → 2.0.1 acreditó firma, rechazo de un paquete alterado, instalación y reversión manual. Un corte comprobado durante la descarga conservó la instalación anterior. WebView2 conservó el tema claro en el perfil de ensayo tras actualizar. Quedan la compatibilidad comercial y la validación física en otro Windows. El canal comercial requiere su propia configuración y custodia de firma.

## Homologación de dos clientes Windows (A-006)

Registrar en una ficha privada la fecha, commit de cada cliente, SHA-256 del instalador, versión de backend y migración, entorno, perfiles, pasos, resultados y enlaces a la evidencia. Usar dos computadores y cuentas independientes. Las escrituras de ensayo se ejecutan en MariaDB aislada con datos sintéticos.

| Caso | Criterio observable | Evidencia |
|---|---|---|
| Instalación y actualización | Instalar y actualizar desde la versión anterior, conservar identidad y ajustes, iniciar por HTTPS desde otra red y comprobar el procedimiento de reversión | Versiones, SHA-256, resultado de instalación y conexión |
| Identidad y perfiles | Verificar inicio de sesión por RUT, TOTP cuando corresponda, aprobación y revocación. Comprobar un proyecto asignado y otro ajeno con la misma sesión | Casos permitidos y rechazados, sin nombres ni credenciales en evidencia pública |
| Sincronización y H09 | Editar un recurso compartido y medir cuándo lo observa el segundo cliente. Abrir el mismo presupuesto en ambos, guardar en A y comprobar HTTP 409 y conservación de los cambios locales en B. Reconciliar y comprobar que otro presupuesto conserva su revisión | Tiempos medidos, revisión previa y nueva, rechazo y reconciliación |
| D-01 | Verificar precio 0,0049 con consumo y factor 1,000001, costo unitario exacto 0,0049000098000049 y subtotal de $0,49 para cantidad 100 | Comparar API, cliente, CSV y PDF |
| Emisión histórica | Emitir el caso de $55.000,00, guardar el SHA-256 del PDF y cambiar el precio maestro. El PDF histórico conserva bytes y monto | SHA-256 antes y después, nuevo precio y resultado observado |
| Accesibilidad nativa | Verificar Bloq Mayús y Bloq Num en login y registro, ambos temas, Tab, foco y Escape, escalado Windows 100 % y 125 % si está disponible | Resultado por equipo, tema y escala efectiva |

Los resultados Playwright con API simulada, dos instancias en un único equipo y las pruebas unitarias aportan evidencia de sus respectivos casos. La aceptación física requiere ambos equipos.

### Importación de catálogos

La versión candidata requiere cliente y backend compatibles con `/v1/catalog/import/`. Antes de habilitarla en producción, comprobar la configuración del proxy para solicitudes de hasta 1 MiB, autorización de catálogo, confirmación con huella e If-Match, respaldo y rollback; realizar el ensayo completo con datos sintéticos en un entorno aislado.

### Recuperación administrativa de contraseña

El candidato requiere aplicar previamente `database/013_worker_password_resets.sql` en MariaDB y verificar su instalación en una restauración aislada. El administrador entrega el código de un solo uso por un canal privado; caduca a los 15 minutos. La recuperación invalida las sesiones anteriores. Los respaldos lógicos excluyen códigos pendientes; tras restaurar, se debe generar uno nuevo. Antes de producción se requieren respaldo probado, control de acceso, validación del cliente y rollback autorizado.
