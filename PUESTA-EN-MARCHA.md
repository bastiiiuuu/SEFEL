# Puesta en marcha central

## Publicación

El remoto oficial es https://github.com/bastiiiuuu/SEFEL. Solo A publica versiones oficiales. Usar el commit integrado aprobado, un único identificador comercial, manifiesto SHA-256 y evidencia de instalación nativa. Vincular la versión del cliente con el binario del backend, la API y las migraciones aplicadas. No usar la etiqueta de versión del endpoint como prueba de identidad del binario.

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

Usar `server_main.py backup --help` con la cuenta y el destino privados aprobados. Programar la ejecución según el sistema operativo del servidor. Comprobar diariamente el marcador de último respaldo, disco, salud HTTPS y estado del servicio. Ensayar periódicamente una restauración en un esquema vacío aislado y verificar registros, usuarios, presupuestos y PDF. Definir la retención antes de automatizar la eliminación.

## Entrega operativa de B a A

Registrar tarea, commit, alcance SEFEL, prerrequisitos, comandos, rutas privadas como marcadores, impacto, respaldo, restauración comprobada, reversión, criterios para abortar y comprobaciones posteriores. A verifica la identidad del servicio y el esquema en el host autorizado antes de ejecutar. B continúa sus tareas locales mientras espera el resultado sanitizado. No consultar otros servicios alojados en la VPS.
