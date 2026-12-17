# Diagnóstico de integridad de respaldos

Ejecutar desde la raíz con una copia cerrada de un respaldo lógico SQLite de esquema 6, obtenida previamente por un operador autorizado.

```powershell
python backend/tools/audit_snapshot.py RUTA_PRIVADA_COPIA.sqlite3
```

Antes de publicar la huella, el respaldo programado comprueba la integridad de SQLite y aplica las validaciones de dominio de la restauración lógica. Si falla una validación, conserva la copia anterior y no registra un respaldo exitoso.

El diagnóstico usa SQLite en modo de solo lectura y una sola transacción. Muestra conteos JSON sin rutas, identificadores, datos personales, claves ni valores de negocio. El código de salida es 0 si no detecta errores, 1 si detecta inconsistencias y 2 si el archivo no se puede evaluar. Conservar la salida junto al informe de restauración en el entorno de ensayo.

| Errores | Observaciones para revisión |
| --- | --- |
| Fallo de integridad SQLite o claves foráneas | Borrador sin líneas |
| Emitido sin líneas o sin subtotal congelado | Emitido sin PDF, compatible con una generación posterior |
| Códigos duplicados por catálogo o tipo de contacto | Partida activa sin APU activo o APU activo asociado a un recurso inactivo |
| Pago asociado a un compromiso de otro proyecto o categoría | Gastos anulados y grupos de compromisos similares |
| Pagos contabilizados por encima del compromiso o saldo imposible de verificar | Gastos pendientes de revisión cuando el esquema los registra |
| Valores no finitos, negativos o cero donde se exige un valor positivo | |
| PDF con firma inicial o SHA-256 inválidos | |
| Adjuntos con segmentos incompletos, desordenados o huella distinta | |
| Entradas de bitácora con responsable visible, fecha UTC o texto inválidos | |
| Vínculos de revisión, precios, vigencias y confirmaciones inconsistentes si existen las tablas correspondientes | |

Coincidencias de compromisos requieren revisión humana porque pueden representar operaciones distintas. La herramienta tampoco vuelve a evaluar el cálculo de los emitidos con reglas actuales. La protección de bases operativas consiste en aceptar únicamente archivos locales de respaldo, sin modo servidor ni conexión MariaDB. No cubre el esquema nativo, los grants, el proxy o las sesiones. Los respaldos de dominio deben seguir pasando por un ensayo de restauración para validar el servicio.

El campo `checked_optional_groups` indica qué extensiones estaban presentes y se revisaron. Los respaldos antiguos se pueden auditar aunque carezcan de una extensión completa. Si solo está presente una parte de la extensión, el informe señala la omisión. Cuando existe la revisión de gastos, el saldo se contrasta usando únicamente los pagos reconocidos y aprobados. El diagnóstico compara importes exactos y comprueba integridad sin reescribir el archivo. Para la bitácora, `project_log_entry_invalid` cuenta las entradas que la restauración rechazaría. Los respaldos anteriores a la migración 014 pueden conservar el nombre del responsable sin su cuenta.

Evidencia: 114 pruebas backend aprobadas en 61,722 segundos con Python 3.13 y MariaDB 11.4.13 aislada, con tres métodos GUI fuera de la suite. La copia SQLite exportada desde MariaDB se auditó sin errores y se restauró con autenticación, total 55.000 y PDF idéntico. Un fixture separado ejercitó una falta de PDF permitida y un hash incorrecto. El SHA-256 del archivo de entrada coincidió antes y después del diagnóstico.

## Diagnóstico de códigos temporales en la recuperación nativa

Para homologar un volcado nativo sobre una MariaDB desechable con 013, ejecuta `backend/tools/check_native_restore.py` con su configuración privada, el definidor esperado y `--require-empty-worker-resets`. El diagnóstico exige que la tabla exista y esté vacía. Informa `missing`, `populated` o `empty` sin mostrar su contenido. El código de salida 1 indica un estado incompatible con la aceptación. Coordina el procedimiento de recuperación con A antes de habilitar la API. [Coordinación #159](https://github.com/bastiiiuuu/SEFEL/issues/159)
