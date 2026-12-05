# SEFEL Ingeniería y Construcción 2.0

Cliente Windows con React, TypeScript y Tauri. FastAPI ejecuta las operaciones de negocio y MariaDB almacena los datos centrales. Las llamadas del cliente comercial usan HTTPS mediante un proxy inverso.

Para retomar el desarrollo, empieza por [AGENTS.md](AGENTS.md), el [tablero de tareas](TASKS.md) y la [bitácora](PROGRESS.md). La [matriz](REQUIREMENTS-MATRIX.md) enlaza los requisitos de la especificación con el código y las pruebas.

- `desktop/` contiene el cliente, sus pruebas y la compilación nativa.
- `backend/` contiene la API, el dominio, la generación de PDF y las herramientas de operación.
- `database/` contiene el esquema y las migraciones.
- [Identidad y trabajadores](backend/docs/IDENTIDAD-TRABAJADORES.md) explica la inicialización privada del propietario, el registro por RUT y la recuperación.
- [Restauración](RESTORE-RUNBOOK.md) y [migraciones](MIGRATIONS.md) documentan las operaciones sobre bases.

Para validar el cliente, ejecuta `npm ci`, `npm run typecheck`, `npm run lint` y `npm test` desde `desktop/`. El backend usa Python 3.13 y `backend/requirements-test.txt`. La suite se ejecuta con `python backend/tools/run_tests.py`. Las pruebas de integración requieren una MariaDB local desechable de nombre `sefel_test_*`.

Para compilar el cliente comercial en Windows, instala PowerShell 7 y configura el toolchain GNU. Desde `desktop`, ejecuta `npm run tauri:build -- -Origin https://HOST-APROBADO`. El origen HTTPS queda fijado en el cliente, la CSP y el permiso de red de Tauri. La aceptación comercial requiere un servidor autorizado y un certificado válido. Los artefactos, configuraciones privadas y respaldos se guardan fuera de Git.

Después de compilar, ejecuta `desktop/tools/package-portable.ps1 -BuildDirectory desktop/src-tauri/target/x86_64-pc-windows-gnu/release -Destination <ruta-privada>/SEFEL-Portable.zip`. El script comprueba el ejecutable y `WebView2Loader.dll` dentro del ZIP y devuelve el SHA-256 del paquete. En el segundo Windows, extrae ambos archivos en la misma carpeta. Para instalación normal, usa el instalador NSIS generado por la compilación.
