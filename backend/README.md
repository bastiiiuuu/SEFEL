# SEFEL Backend 1.8.0-rc5 — entrega independiente para desarrollador B

Origen: Codigo/ del ZIP SEFEL-Redisenado-RC5.zip, sin usar SEFEL 2.0. La procedencia histórica se conserva en PROVENANCE.json; los módulos modificados ya no conservan necesariamente sus bytes originales. Se añadieron herramientas y documentación de desarrollo.

**Versión de esta fuente: 1.8.0-rc5, esquema 6. Versión desplegada en VPS: NO CONFIRMADA EN ESTA ENTREGA.** Debe confirmarla posteriormente el desarrollador A. No asumir igualdad entre cliente, fuente y servidor. No se accedió ni modificó la VPS, SEFEL 2.0 o GitHub.

## Instalación Windows
Usar Python 3.13 x64 y MariaDB 11.4 (comprobada localmente 11.4.13). Desde esta carpeta:
```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-test.txt
```
Para ejecución sin pruebas basta requirements.txt. DEPENDENCIAS-VERIFICADAS.txt registra el entorno usado; las dependencias transitivas también están fijadas allí.

## MariaDB aislada
Crear una instancia de desarrollo en 127.0.0.1:3307 con directorio de datos independiente. No reutilizar servicios, bases o credenciales de producción. En el cliente SQL de esa instancia, con una cuenta administrativa LOCAL, ejecutar sustituyendo el secreto:
```sql
CREATE DATABASE sefel_dev_b CHARACTER SET utf8mb4 COLLATE utf8mb4_bin;
CREATE USER 'sefel_dev_b'@'127.0.0.1' IDENTIFIED BY 'REEMPLAZAR_CON_SECRETO_LOCAL';
GRANT ALL PRIVILEGES ON sefel_dev_b.* TO 'sefel_dev_b'@'127.0.0.1';
```
El permiso de esquema se limita a desarrollo: la inicialización crea tablas y triggers. No es un modelo de permisos para producción. La cuenta puede requerir configuración local de privilegios para triggers según la instalación de MariaDB.

## Configuración y ejecución
El archivo .env.example es una referencia, no contiene secretos válidos y NO se carga automáticamente. Configurar variables en la terminal:
```powershell
$env:SEFEL_DB_HOST='127.0.0.1'
$env:SEFEL_DB_PORT='3307'
$env:SEFEL_DB_NAME='sefel_dev_b'
$env:SEFEL_DB_USER='sefel_dev_b'
$env:SEFEL_DB_PASSWORD=[System.Net.NetworkCredential]::new('',(Read-Host 'Clave MariaDB local' -AsSecureString)).Password
$env:SEFEL_ADMIN_NAME='admin_local'
$env:SEFEL_ADMIN_PASSWORD=[System.Net.NetworkCredential]::new('',(Read-Host 'Clave nueva de cuenta SEFEL local' -AsSecureString)).Password
.\.venv\Scripts\python.exe tools/local_backend.py init
.\.venv\Scripts\python.exe tools/local_backend.py serve
```
init exige una base vacía, crea esquema 6 y cuenta local; no inserta DEMO. No usar init sobre una base con datos. serve no provisiona ni reemplaza cuentas. Health local: http://127.0.0.1:8766/health . HTTP se limita a loopback de desarrollo; producción requiere HTTPS administrado por A. runtime/ contiene sesiones/caché generados localmente: no compartirlos ni versionarlos.

La cuenta creada por `init` administra seguridad. Desde ella se crean las cuentas individuales de negocio antes de operar con catálogos y presupuestos. El lanzador de desarrollo habilita DEMO explícitamente y exige códigos automáticos en las altas normales. El punto de entrada central deshabilita DEMO. La opción central `--automatic-codes` se valida con A antes de activarla.

## Pruebas
```powershell
.\.venv\Scripts\python.exe tools/run_tests.py
```
Sin configuración MariaDB, la prueba de integración real se omite y se informa. Para activarla crear otra base VACÍA sefel_test_b y una identidad LOCAL con permisos para crear bases sefel_test_* e identidades efímeras: la prueba original comprueba provisión además de migración. Ver docs/PRUEBAS.md. No reutilizar sefel_dev_b para la suite de integración.

## Entrega
docs/ contiene arquitectura, contrato generado desde las firmas reales y pruebas. schema/ contiene DDL sin datos y triggers separados. evidence/ contiene resultados de esta preparación. MANIFEST-SHA256.json permite verificar cada archivo. El hash del ZIP se entrega en SEFEL-Backend-RC5.zip.sha256 fuera del ZIP.

### Rotación del registro técnico

La API escribe el registro operativo y de errores en `server.log` junto al archivo privado indicado por `--state`. En el arranque se pueden ajustar `--log-max-bytes` y `--log-backup-count`. Los valores iniciales son 2 000 000 bytes y tres archivos rotados. La configuración exige valores positivos. La auditoría de operaciones de negocio se guarda en la base y conserva sus propios controles de acceso y retención.
