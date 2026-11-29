# Backend RC5
La fuente original informa VERSION=1.8.0-rc5 y esquema 6. La API usa FastAPI y RPC HTTP v1; core.Store contiene autenticación, permisos, validaciones, cálculo y persistencia SQLite de referencia. academic_features.py y business_rules.py extienden las operaciones del dominio. documents.py produce documentos/PDF; backup_exports.py prepara exportaciones.

MariaStore hereda Store y adapta SQL, transacciones, bloqueos y protecciones de documentos a MariaDB. La base MariaDB guarda el negocio; api_server mantiene sesiones y bloqueos IP en un archivo SQLite independiente. El caché de documentos y los registros son locales al servidor. Los clientes no reciben credenciales MariaDB.

server_main.py es la entrada original para serve/provision/migrate/backup/upgrade. local_backend.py es una herramienta nueva exclusiva de desarrollo: configura MariaDB mediante variables de entorno, exige loopback y nombre sefel_dev_* o sefel_test_*, y no conoce producción. No cambia los módulos RC5.

remote_store.py, wire.py y user_notices.py se incluyen como cliente de protocolo y soporte de pruebas, sin GUI. demo_data.py contiene solo fixtures. No se necesitan React, Tauri ni CustomTkinter para este backend.

El esquema SQLite se define y actualiza en core.py y sus extensiones. schema_from_sqlite genera el DDL MariaDB y protection_triggers agrega protecciones de emisión. migrate_to_maria.py valida esquema 6, exige destino vacío, verifica filas/hashes y genera respaldo local del origen. upgrade_maria.py permite la transición existente de esquema 5 a 6. No aplicar estas herramientas a una base ajena ni a producción.
