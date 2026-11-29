# Respaldo y restauración

## Lista para una futura intervención autorizada de A

- Identificar commit/backend real, Python, dependencias resueltas, MariaDB, esquema, proxy, servicio y configuración sanitizada; conservar artefacto y configuración anteriores.
- Autorizar ventana, impedir escrituras durante copia/cambio y definir responsables y criterios para abortar.
- Generar respaldo empresarial SQLite (sin identidades) y snapshot completo de dominio; verificar SHA-256, integridad y claves foráneas. Guardar en almacenamiento privado independiente.
- Respaldar infraestructura por separado: MariaDB nativa con triggers, rutinas/eventos si existen, usuarios/grants, configuración, certificados y servicio. El snapshot SQLite NO es un dump nativo ni conserva todo el servidor. Comandos y recuperación PITR dependen del inventario, binlogs y ensayo de A.
- Restaurar en destino aislado vacío; verificar usuarios/roles, login, conteos, totales congelados y bytes/SHA-256 del PDF. El respaldo empresarial solo no restaura cuentas.
- Conservar entorno Python/configuración anterior. Rollback de aplicación: detener nueva versión y recuperar artefacto/configuración anterior compatible; no degradar esquema 6 automáticamente.
- Restaurar datos solo con autorización y plan para escrituras posteriores al respaldo. Preferir nueva base validada antes de cambiar destino. Las sesiones temporales no están en el snapshot; decidir revocación explícita.
- Después: health/versión, TLS, los tres perfiles, permisos, DEMO 403, códigos, H09, emitidos/PDF y conciliación financiera. Registrar evidencias sanitizadas y aceptación de A/B.

Comandos de servicio/proxy y ejecución en producción: bloqueados por inventario y autorización de A. B no accedió a la VPS.

- `backup` por RPC entrega el respaldo empresarial. Elimina usuarios y auditoría, compacta y verifica integridad y claves foráneas. Está limitado a 20 MB. Sirve para datos empresariales, sin recuperación de identidad.
- `server_main.py backup` crea un snapshot SQLite completo de las tablas de negocio y autenticación y un archivo `.sha256`. Tratar ambos como material privado. Las sesiones temporales están en otra SQLite y no se restauran con el snapshot.
- El snapshot recupera el dominio SEFEL. Para recuperación completa de infraestructura, A debe respaldar por separado configuración de servicio y MariaDB, y evaluar un respaldo nativo cuando se necesite recuperación a un punto en el tiempo o conservación de objetos fuera de SEFEL.

Para restaurar en un ensayo, preparar una MariaDB aislada con esquema de destino nuevo y vacío. Crear dos configuraciones privadas con destinos distintos. Sustituir las rutas de ejemplo por archivos privados fuera del repositorio.

```powershell
python backend/src/server_main.py backup --config runtime/origen-privado.json --destination runtime/backups
Get-FileHash -Algorithm SHA256 -LiteralPath runtime/backups/RESPALDO.sqlite3
python backend/src/server_main.py migrate --source runtime/backups/RESPALDO.sqlite3 --config runtime/destino-privado.json --report runtime/restauracion.json
```

Comparar el hash con el `.sha256` antes de importar. Revisar que las tablas del informe coincidan. Iniciar con una cuenta de ensayo y comparar número de registros, estado del emitido, cantidades, importes y SHA-256 del PDF recuperado. Conservar el origen. Ante una verificación fallida, aislar el destino incompleto y mantener el servicio en la base anterior. Un cambio de base operativa corresponde a A.
