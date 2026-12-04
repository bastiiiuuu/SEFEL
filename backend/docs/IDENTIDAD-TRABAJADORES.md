
## Identidad y administración de trabajadores

La extensión `database/001_worker_identity.sql` añade dos tablas a una base 6 existente. Se ejecuta una sola vez, en una copia de ensayo, tras respaldo y con el servicio detenido. El esquema limpio ya incluye ambas tablas. La extensión no eleva ninguna cuenta histórica por defecto. Una instalación nueva usa `backend/tools/initialize_owner.py --help` desde una consola privada para crear un dueño único y una identidad de ejecución MariaDB de alcance limitado. La configuración y el informe permanecen fuera del repositorio. La recuperación interactiva usa `backend/tools/recover_owner.py --help` junto a MariaDB. Sustituye la contraseña y revoca sesiones previas. Requiere acceso del operador al servidor y sus archivos privados.

El propietario tiene permisos comerciales y de seguridad. Administrador técnico conserva seguridad sin permiso comercial. Los perfiles comerciales de trabajador siguen siendo Cargo Mayor y Jefe de Terreno. Solo el propietario puede asignar el rol de administrador técnico o gestionar una cuenta con ese rol. Los cambios de perfil, desactivación y revocación avanzan la versión de autenticación en MariaDB. Los archivos de sesión solo conservan el digest del token.

Las operaciones de bloqueo y desbloqueo aplican la misma jerarquía dentro de la transacción. Los administradores técnicos pueden gestionar los bloqueos de trabajadores. El propietario gestiona las cuentas administrativas. La recuperación del propietario bloqueado se realiza desde la consola privada.

Administración genera una invitación de 24 horas que se entrega por un canal privado. La solicitud requiere RUT, invitación, nombres, apellidos, correo y contraseña. El servidor normaliza el RUT y consume la invitación dentro de la transacción. Solo una aprobación crea una cuenta. Las contraseñas se guardan con PBKDF2-HMAC-SHA256 y sal individual. El registro público devuelve un mensaje uniforme para invitaciones incorrectas o inexistentes. El respaldo de negocio excluye expedientes, credenciales, propietario y auditoría.

Staging usa 127.0.0.1:18766 e identificador separado. Aprobar un destino HTTPS comercial requiere configurar el host en Vite, la CSP y la capacidad de red de Tauri.

### Restablecimiento temporal para trabajadores

B-029 prepara en MariaDB la emisión y el canje de códigos de un solo uso. La migración aditiva `database/013_worker_password_resets.sql` se ensaya después de la extensión de identidad. El backend conserva solo el SHA-256 del código y su fecha de vencimiento. El canje cambia la contraseña y avanza la versión de autenticación del trabajador en la misma transacción. Los bloqueos de cuenta y la inscripción TOTP se conservan.

La copia lógica SQLite excluye el estado temporal. En una recuperación con volcado nativo, descartar las solicitudes pendientes antes de habilitar el flujo y emitir nuevos códigos cuando corresponda. A y B deben acordar la propuesta de HTTP en `API-CONTRACT.md` antes de habilitar el acceso del cliente.
