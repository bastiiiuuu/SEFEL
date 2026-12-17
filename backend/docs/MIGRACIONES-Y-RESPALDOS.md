# Esquema, migración y recuperación

El esquema actual es 6. schema/mariadb-schema6.sql contiene DDL generado de una base SQLite vacía RC5; schema/mariadb-protection-triggers.sql contiene triggers con delimitadores para el cliente MariaDB. No ejecutar ambos después de init: init ya genera todo. No contienen registros de usuarios ni datos de negocio. Se recomienda init para la primera ejecución local.

Desde la raíz, comandos originales (configuración JSON PRIVADA de la instancia local, nunca adjunta a la entrega):
```powershell
python src/server_main.py migrate --source runtime/origen-prueba.sqlite3 --config runtime/config-private.json --report runtime/migracion.json
python src/server_main.py backup --config runtime/config-private.json --destination runtime/backups
python src/server_main.py upgrade --config runtime/config-private.json --backups runtime/backups --report runtime/upgrade.json
python src/server_main.py upgrade --config runtime/config-private.json --rollback-report runtime/upgrade.json
```
El formato privado es {"host":"127.0.0.1","port":3307,"database":"sefel_dev_b","user":"sefel_dev_b","password":"REEMPLAZAR_CON_SECRETO_LOCAL"}. La herramienta nueva local_backend.py no requiere este archivo, usa variables de entorno.

migrate solo admite destino vacío y esquema fuente 6, valida estructura y compara hashes/conteos. El respaldo completo contiene autenticación: mantenerlo privado. Para ensayar restauración crear OTRA base aislada vacía y ejecutar migrate con el snapshot de prueba; no sobrescribir la original. Verificar login, partidas, totales, emitidos y PDF después. La suite comprueba exportación/integridad/migración; no sustituye un simulacro operacional completo de recuperación.

Antes de crear tablas en MariaDB, `migrate` comprueba que los emitidos tengan partidas y subtotales congelados válidos. Si existe un PDF almacenado, compara su SHA-256 con el contenido. Los emitidos pendientes de generación de PDF conservan ese estado. Si aparece un error en el ensayo, conservar el archivo de origen y el diagnóstico y revisar una copia con `backend/tools/audit_snapshot.py`.

Antes de crear la copia previa y las tablas de destino, la restauración lógica verifica que cada abono corresponda al mismo proyecto y categoría que su compromiso. La suma exacta de los pagos contabilizables se compara con el importe del compromiso. Los gastos anulados quedan fuera de la suma. Una inconsistencia se informa antes de copiar las filas.

upgrade es la transición original 5 -> 6, no una migración del rediseño RC5. Su rollback valida huellas originales y rechaza cambios posteriores incompatibles; no es restauración universal ni debe forzarse. Las migraciones experimentales deben versionarse aparte y ensayarse en una instancia desechable. Este paquete no autoriza cambios en producción ni ejecuta servicios remotos.

## Propuesta de continuidad para homologación

El propietario debe acordar los objetivos tras una restauración con un volumen representativo. La siguiente propuesta da criterios medibles para ese ensayo.

| Control | Propuesta inicial |
|---|---|
| RPO, pérdida de datos tolerable | Hasta 24 horas desde la última copia recuperable. Verificar el punto de recuperación con el último movimiento confirmado presente en el destino. |
| RTO, tiempo objetivo de recuperación | Hasta 60 minutos desde la declaración del incidente hasta recuperar el acceso autenticado, comprobar un PDF archivado y conciliar un saldo. Medir también por separado el tiempo hasta validar los datos restaurados. |
| Frecuencia | Un respaldo programado cada 12 horas y una copia previa a cambios de esquema autorizados. Comprobar la edad de la última copia verificada. |
| Ubicación y retención | Copia de trabajo en un volumen privado y copia independiente fuera del servidor. Conservar siete días de copias programadas y cuatro copias semanales. |
| Cifrado y accesos | Cifrar las copias en tránsito y en reposo. Guardar las claves por separado y reservar el acceso a la cuenta de respaldo y los operadores de recuperación autorizados. |
| Responsables | A coordina infraestructura, horarios, alertas y homologación comercial. B prepara el ensayo aislado, comprueba la integridad y registra los resultados. El propietario aprueba los objetivos y cualquier intervención comercial. |

Mantén al menos una copia cifrada fuera de línea y ensaya su restauración periódicamente. [Guía de continuidad de CISA](https://www.cisa.gov/sites/default/files/2025-03/StopRansomware-Guide%20508.pdf#page=5)

Registra la hora del último movimiento confirmado que se espera recuperar, la hora del incidente simulado y el tiempo hasta validar los datos. Después, inicia la aplicación contra el destino aislado y confirma una lectura autenticada antes de cerrar la medición del servicio. Una conexión al puerto o una respuesta de `/health` solo confirma que el proceso responde.

En el ensayo local `7b9c216` con MariaDB 11.4.13, el movimiento confirmado antes del volcado se recuperó. Un segundo movimiento confirmado después del volcado quedó fuera. El último movimiento recuperable tenía 1,08 s de antigüedad al simular el incidente. Se verificaron los datos en 5,80 s y el acceso autenticado al PDF y al tablero en 7,58 s. La copia era sintética y mide el procedimiento de laboratorio. Los objetivos comerciales se validan en la homologación de A-002.
