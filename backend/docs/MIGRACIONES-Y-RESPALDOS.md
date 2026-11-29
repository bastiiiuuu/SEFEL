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

upgrade es la transición original 5 -> 6, no una migración del rediseño RC5. Su rollback valida huellas originales y rechaza cambios posteriores incompatibles; no es restauración universal ni debe forzarse. Las migraciones experimentales deben versionarse aparte y ensayarse en una instancia desechable. Este paquete no autoriza cambios en producción ni ejecuta servicios remotos.
