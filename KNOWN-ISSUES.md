## A-002 · Recuperación y continuidad del respaldo comercial

En el ensayo del 14-12-2026 el respaldo nativo diario produjo una copia y la restauración aislada verificó tablas, disparadores, integridad y bloqueo de cambios de un presupuesto emitido. No se acreditó la recuperación de PDF históricos ni el inicio de sesión en el servidor restaurado. En esa fecha no había copia externa ni retención automática; la alerta ante fallos aún no estaba acreditada. La cuenta de respaldo tenía privilegios TRIGGER y EVENT sobre el esquema comercial: revisar una alternativa con menor privilegio sin perder objetos recuperables. Comprobar la renovación real del certificado.

## Ensayo local de recuperación nativa · 2026-12-13

En la instancia MariaDB aislada con 596 esquemas acumulados, la lectura de `information_schema.TRIGGERS` excedió el tiempo configurado en `test_native_restore_check.py`. Las otras 23 pruebas de respaldo y restauración aprobaron. La misma prueba aprobó en una instancia MariaDB aislada nueva. La relación causal con el número de esquemas no está demostrada; la limpieza de tres familias de ensayos está preparada localmente; otras familias siguen acumulando esquemas. Falta homologar la recuperación comercial en A-002.

# KNOWN-ISSUES.md — Registro de Consideraciones y Estado Operativo

## B-022 · Definidor ausente en una restauración nativa

La presencia de las diez definiciones en un volcado importado solo acredita su inventario. En MariaDB 11.4.13 aislada, el primer intento de escribir en el presupuesto sintético devolvió 1449 al faltar la cuenta ejecutora. La comprobación de B-022 distingue ese estado de una restauración con el definidor bloqueado y los permisos previstos.

## B-047 · Dos importaciones al mismo destino superaban la comprobación de vacío

En `2bf07c2`, la segunda importación podía completar la carga mientras la primera ya había comprobado que el destino estaba vacío. La regresión lo reproduce con dos conexiones MariaDB 11.4.13 y fuentes distintas. La corrección `5e9570c` rechaza el segundo comando antes de copiar o escribir en el destino. El commit está integrado en main; falta homologación del procedimiento comercial.

## B-008 · Copia incompleta aceptada como respaldo

En el backend base un esquema 6 con una tabla obligatoria ausente podía producir un SQLite aparentemente íntegro. La plantilla SQLite creaba la tabla vacía y la exportación omitía el origen faltante. Se reprodujo en MariaDB aislada al retirar temporalmente la tabla de asignaciones de un esquema sintético. La corrección `3f99ae8` rechaza el respaldo y retira el archivo de ese intento. El commit está integrado en main; falta homologación comercial. Véase `RESTORE-RUNBOOK.md`.

## B-023 · Sesiones durante la recuperación de datos

El archivo `--state` de la API contiene tanto sesiones como inscripciones TOTP, códigos de recuperación y política de inactividad. El procedimiento de recuperación requiere revocar las sesiones sin reemplazar ni recuperar una versión anterior del estado de seguridad. La prueba con una segunda instancia MariaDB acredita el procedimiento manual en ensayo.

> **SEFEL 2.0** — Cliente Desktop Windows x64

---

## 1. Conectividad y Transporte de Red

### 1.1 Transporte Nativo HTTP de Tauri (`tauri-plugin-http`)
- **Motivo de diseño:** El cliente definitivo se comunica exclusivamente con la API central alojada en la VPS de producción (`https://sefel.example.invalid`).
- **Comportamiento:** En Windows WebView2, las peticiones que se ejecutan desde el contexto del navegador (`window.fetch`) son interceptadas o bloqueadas por políticas de seguridad de origen cruzado (CORS) y validación de nombres de host TLS cuando se utiliza directamente una dirección IP pública.
- **Solución implementada:** Se integró `@tauri-apps/plugin-http` respaldado por `reqwest` en Rust. El transporte HTTP nativo realiza la validación criptográfica TLS con los certificados del almacén nativo de Windows y envía las peticiones sin restricciones de CORS de navegador.
- **Estado:** ✅ Completamente resuelto y verificado en la versión Release.

---

## B-046 · Pico de memoria en restauraciones con adjuntos

En `2bf07c2`, la verificación cargaba los BLOB completos de cada tabla en ambas conexiones. Se reprodujo con cuatro comprobantes y un documento sintéticos en MariaDB aislada. La lectura incremental de `d2b041c` conserva el cotejo de huellas y recuentos y está integrado en main; queda pendiente la homologación comercial.

## B-026 · Riesgo de reemplazar el origen con el informe de migración

En `af91220`, pasar el SQLite de origen también como ruta de informe lo reemplazaba con un JSON después de importar. En consulta posterior, la base sintética de destino tenía 25 tablas. El cambio `8593730` rechaza salidas ocupadas antes de crear tablas y conserva copias anteriores aunque coincida el segundo de inicio.

## 2. Dependencias de Ejecución en Windows

### 2.1 Carga Dinámica de WebView2 (`WebView2Loader.dll`)
- **Motivo:** El motor gráfico de Tauri 2 en Windows depende de Microsoft Edge WebView2. Cuando se compila con la cadena de herramientas MinGW-w64 (`x86_64-pc-windows-gnu`), el cargador de WebView2 se vincula de forma dinámica.
- **Solución implementada:** 
  1. El archivo `WebView2Loader.dll` oficial x64 se incluye y distribuye junto a `SEFEL.exe`.
  2. El paquete portátil `SEFEL-Portable.zip` contiene tanto `SEFEL.exe` como `WebView2Loader.dll`.
  3. El instalador ejecutable `SEFEL_Setup.exe` (generado vía NSIS) instala automáticamente el ejecutable y sus dependencias en el sistema, asegurando el inicio autónomo sin requerir terminales ni herramientas de desarrollo.
- **Estado:** ✅ Completamente resuelto y verificado desde carpetas aisladas fuera del árbol de compilación.

---

## B-036 · Éxito anticipado del respaldo programado

Una falla de lectura al calcular la huella podía dejar una copia sin marca SHA-256 y un evento de respaldo exitoso. También se podía sustituir una marca que ya existía. La corrección publica la huella con creación exclusiva y registra el evento cuando el SQLite y su SHA-256 ya están verificados. Pendiente de integración.

## 3. Arquitectura Centralizada vs Modo Desconectado

### 3.1 Política de Almacenamiento Local
- **Directriz estricta:** La aplicación de producción NO utiliza base de datos SQLite local ni sincronizaciones bidireccionales asíncronas no autorizadas.
- **Comportamiento ante desconexión:** Si se interrumpe la conexión de red con la VPS, la aplicación mantiene en memoria los datos recientemente consultados mediante la caché en caliente de TanStack Query (`staleTime: 5 min`, `gcTime: 30 min`) y presenta un indicador visual no intrusivo («Aviso de conexión: No se pudo sincronizar en tiempo real con el servidor»).
- **Mutaciones:** Cualquier operación de escritura (`save_budget`, `issue`, `add_expense`, etc.) requiere conectividad activa y token de sesión válido. Si la conexión falla, la mutación se rechaza de forma segura sin corromper el estado remoto.

---

## B-039 · Respaldo lógico ante un esquema adelantado

Una versión del backend podía generar una copia lógica verificable que omitía tablas de una migración aditiva posterior. La corrección cancela el intento e identifica las tablas visibles que faltan o que todavía no soporta. Pendiente de integración.

## 4. Validación de RUT Chileno y Reglas de Negocio

### 4.1 Algoritmo Módulo 11
- En los módulos de Administración de Trabajadores (`AdminPage`), Contactos (`ContactsPage`) y Datos de Empresa (`SettingsPage`), los campos de identificación tributaria aplican el algoritmo canónico chileno Módulo 11 con dígito verificador (`0-9`, `K`).
- En la pantalla de inicio de sesión (`LoginPage`), el campo de usuario acepta tanto el nombre de usuario corto (`admin`, `cargomayor`, etc.) como el RUT del trabajador con o sin puntos y guión.

---

## B-040 · Restricciones locales importadas al destino

Una copia SQLite con un índice único añadido localmente podía trasladar esa regla a MariaDB. La corrección obtiene las definiciones del esquema vigente y conserva la validación y el cotejo de filas del origen. Pendiente de integración.

## 5. Diálogos de Interfaz, Gráficas y Delimitación Académica

### 5.1 Eliminación de Diálogos de Navegador (`tauri.localhost dice`)
- **Problema previo:** El uso de `window.confirm` y `window.alert` mostraba cuadros de diálogo genéricos del navegador con el encabezado `tauri.localhost dice`.
- **Solución implementada:** Se reemplazaron todas las llamadas por el componente estilizado `GlassDialog` y notificaciones `useToast` (`GlassToast`), eliminando por completo cualquier popup del navegador.
- **Estado:** ✅ Resuelto.

### 5.2 Duplicidad de Fechas y Cortes en ECharts
- **Problema previo:** En `Evolución y Flujo Acumulado`, presupuestos con la misma fecha generaban etiquetas temporales repetidas (`11-23`). En gráficos inferiores de 4 columnas, las leyendas se superponían.
- **Solución implementada:** Agregación cronológica por fecha única en formato chileno `DD/MM`, cuadrícula 2x2 espaciosa con resúmenes centrales en las donas y leyendas laterales ordenadas.
- **Estado:** ✅ Resuelto.

### 5.3 Generación Automática de Códigos
- **Comportamiento:** En la creación de nuevos registros (Presupuestos, Partidas, APU, Recursos, Contactos), los campos de código indican `Automático al guardar` y generan secuencias canónicas (`PRE-000001`, `PAR-000001`, etc.) en el backend si el usuario deja el campo vacío.
- **Estado:** ✅ Resuelto.

## B-044 · Pagos de compromisos incoherentes al restaurar

Las claves foráneas de una copia podían ser válidas aunque un pago superara el monto comprometido o estuviera ligado a otra obra o categoría. La restauración lógica comprueba esos vínculos y concilia exactamente los importes antes de crear las tablas. Pendiente de integración.

## 6. Pendientes detectados al preparar revisión — 2026-11-27

### 6.1 ESLint: 7 errores en 5 archivos
- Reproducir: ejecutar `cd desktop` y `npm run lint`.
- Resultado: `@typescript-eslint/no-misused-promises` en BudgetsPage (2), AdminPage (1), ProjectsPage (1) y SettingsPage (1); `jsx-a11y/no-autofocus` en BudgetsPage (1); `react-hooks/immutability` en DashboardPage (1).
- Estado: pendiente; no se alteraron reglas ni se corrigió implementación durante la preparación de commits.

### 6.2 Comprobación de formato bloqueada
- Reproducir: ejecutar `cd desktop` y `npm run format:check`.
- Resultado: Prettier rechaza `tailwindConfig` porque recibe un objeto y espera una cadena en `.prettierrc.json`.
- Estado: pendiente; no se ejecutó formateo masivo.

### 6.3 Cobertura de la entrega para revisión
- `npm test` ejecuta 6 pruebas existentes; no acredita cobertura de los nuevos flujos de diálogo, cubicación ni argumentos opcionales de API.
- E2E, EXE compilado e importación SQL aislada/rollback pendientes en esta preparación.
- `npm run build` pasa con advertencia por tamaño de bundle. Para reproducir: ejecutar ese comando en `desktop`.

## B-045 · Error al confirmar un envío ya registrado

El operador podía encontrar un error de registro duplicado al confirmar el mismo presupuesto después de recargar la vista. El reintento con revisión vigente confirma el proyecto existente. Pendiente de integración.

## Correcciones de auditoría — 2026-11-27

Se corrigieron token en memoria, limpieza de sesión/caché, perfil confirmado por servidor, presentación monetaria exacta con dos decimales, exportación condicionada a consultas exitosas, mensaje de descarga y configuración de producción controlada por despliegue. Se retiraron del índice las bases locales y se eliminaron las tablas de credenciales de la documentación. La revisión de credenciales vigentes y del historial Git corresponde al responsable del servidor.

Pendientes: H03 backend RC5 y pruebas de emisión/restauración; H04 acuerdo de cliente opcional; H06 acuerdo de consulta para Terreno; H09 concurrencia con formularios abiertos; H11 compilación y firma nativa; H12 cobertura E2E nativa. Los binarios publicados pertenecen a la entrega anterior.

El usuario delegó la decisión sobre H04/H06. Se permite cliente vacío al guardar borradores y se habilita consulta de Recursos, Partidas y APU a business. Las mutaciones requieren catalog en formularios y acciones. La emisión y validación efectiva del servidor deben comprobarse en RC5.

## H09 revalidado con fuente RC5 — 2026-11-28

El escenario de pérdida de cambios al reutilizar una revisión global reciente está reproducido. Se añadieron pruebas del comportamiento esperado del servidor con la revisión original, aprobadas con SQLite y MariaDB. La corrección completa depende de que el cliente conserve la precondición por formulario; pendiente de autorización o integración de A. El detalle de los pasos y la aceptación está en backend/docs/H09-CONCURRENCIA.md.

## B-042 · Recálculo accidental al editar la cantidad de una revisión

El editor de cubicación utiliza `add_line`. Antes de la corrección, esa operación sustituía el precio y la composición de una partida de revisión con datos vigentes del catálogo. Ahora conserva su fotografía y actualiza solo la cantidad. Pendiente de integración.

## B-028 · Jerarquía de roles al desbloquear cuentas

En `af91220`, las operaciones de bloqueo y desbloqueo no aplicaban la misma regla de administración para cuentas privilegiadas. `a54cb60` unifica la comprobación de permisos dentro de la transacción. Verificado en FastAPI con ambos motores locales; el commit está integrado en main. Falta homologación comercial.

## B-041 · Adjuntos inconsistentes aceptados al restaurar

Una copia SQLite con un comprobante modificado o un documento de proyecto incompleto podía superar las verificaciones generales y copiarse a MariaDB. La corrección verifica secuencia, tamaño y SHA-256 antes de crear el destino. Pendiente de integración.

## Puesta en marcha central · 2026-11-30

La auditoría autenticada detectó entradas duplicadas y texto con codificación incorrecta. Se conserva la evidencia fuera del repositorio. Sigue pendiente verificar la corrección, la restauración con disparadores, el estado de CI y la homologación nativa con dos clientes.

## B-049 · Reversión histórica con tablas posteriores al informe

En `2bf07c2`, una tabla agregada después del informe de actualización quedaba fuera del cotejo. El ensayo aislado confirmó que la reversión devolvía éxito y marcaba esquema 5 aun con datos en la tabla posterior. `76b7aee` rechaza el inventario discrepante y está integrado en main; falta homologación comercial.

## B-029 · Restablecimiento de contraseña en el cliente pendiente

La recuperación de propietario por consola y los códigos TOTP cubren flujos distintos del restablecimiento de trabajadores exigido por el requisito 71. El módulo transaccional `066a968` está probado en MariaDB aislada. Falta acordar e integrar las rutas con A y homologar el ingreso posterior desde el cliente.

## B-037 · Actualización del vencimiento de sesiones anteriores

Al actualizar archivos de estado antiguos podían quedar sesiones sin fecha tope registrada. La migración asigna el menor plazo entre el vencimiento existente y treinta minutos desde la actualización, y conserva las sesiones que ya tenían un límite absoluto. Pendiente de integración.

## Exposición externa de presentación · 2026-11-30

Quedan pendientes TOTP obligatorio con recuperación, la interfaz de asignaciones, los reportes operativos de Terreno y la homologación de dos clientes sobre HTTPS. La instancia de presentación permanece en loopback.

## B-027 · Integridad de los emitidos durante la importación de respaldo

En `af91220` la comparación de tablas podía confirmar que se copiaron correctamente los bytes de un PDF cuya huella almacenada era inválida. La API del destino rechazó abrirlo. B-027 detecta ese problema y los subtotales congelados faltantes o inválidos antes de crear tablas.

## B-033 · PDF inconsistente al registrar el envío

La base auditada podía crear un proyecto asociado a un PDF cuyo SHA-256 no coincidía con los bytes almacenados. La corrección valida la huella antes de registrar el envío y conserva el rechazo previo cuando todavía falta el PDF. Regresión aprobada en SQLite y MariaDB aislada con datos sintéticos. Pendiente de integración.

## Actualización comercial · 2026-11-30

Falta cotejar el ejecutable activo y el esquema comercial, incluidos los definidores de disparadores, y verificar migración, restauración y clientes desde un segundo equipo.

## B-043 · Familias inconsistentes aceptadas al restaurar

Una copia podía superar las claves foráneas aunque una revisión apuntara a otra raíz, su padre estuviera en borrador o una familia tuviera dos proyectos. La validación aplica las reglas vigentes de linaje y proyecto antes del DDL. Pendiente de integración.

## Validación visual de Administración · 2026-11-30

Pendiente homologación nativa del ajuste de temas y navegación. Abrir Administración en ambos temas, revisar búsqueda y filtros en una ventana estrecha y cambiar entre sus cuatro pestañas.
## B-038 · Referencias redondeadas a cero

Una referencia podía guardarse como cero aunque su precio publicado era positivo. El cálculo de impacto rechazaba luego ese valor. La corrección devuelve 422 antes de escribir en historial y conserva el redondeo HALF_UP a cuatro decimales para referencias que permanecen positivas. Pendiente de integración.

## B-025 · Desbordamiento al guardar costos unitarios derivados en MariaDB

El esquema 6 previo convertía el costo de partida a `DECIMAL(30,8)` para validar su signo. El ensayo produjo un costo de 27 órdenes de magnitud con entradas admitidas y MariaDB devolvió 1264. La migración 012 restaura la paridad con el cálculo `Decimal` y conserva las protecciones de los emitidos. Validado en ensayo aislado. Pendiente de homologar con el candidato integrado.

## B-031 · Celdas numéricas pequeñas en plantillas Excel

En `2bf07c2` la vista previa rechazaba consumos y factores válidos cuando la lectura de una celda numérica representaba su valor en notación exponencial. La corrección normaliza la representación antes de validar los decimales permitidos. Pendiente de integración.

## B-048 · El origen inválido bloqueaba un reintento de provisión

En `2bf07c2`, un SQLite ausente, inválido o con esquema incompatible dejaba un destino vacío que impedía reintentar con el mismo nombre. `ead7356` aplaza la creación y conserva el diagnóstico de origen. Pendiente la integración del [hallazgo #96](https://github.com/bastiiiuuu/SEFEL/issues/96).

## Diferencias de la cotización con la planilla

Queda pendiente homologar visualmente el detalle y el desglose económico completo con la planilla institucional.

## B-032 · Reenvío de comprobantes y adjuntos con contenido incompleto

En `2bf07c2` el identificador previo se devolvía aunque faltaran bytes del archivo. La corrección usa la comprobación de integridad de la descarga antes de confirmar el reenvío. Pendiente de integración.

## Homologación comercial de 64f85b6 · 2026-11-30

Falta iniciar sesión con TOTP y verificar los permisos con el nuevo candidato en un segundo equipo Windows. El HTTPS comercial sigue operativo y declara 1.8.0-rc5. El paquete actualizado se compiló y su CLI se verificó localmente. Quedan pendientes la homologación del paquete contra MariaDB y la transición con rollback antes de publicar.

## B-035 · Fila sin identificar en un CSV inválido

La vista previa perdía el número de fila si el lector CSV rechazaba su estructura después de validar el encabezado. La corrección lleva la línea de inicio al informe y bloquea la confirmación. Pendiente integrar el cambio y conservar el diagnóstico al conectar la importación con el cliente.

## Restauración comercial y segunda estación · 2026-11-30

El informe de la copia comercial restaurada contó diez definidores ausentes. El siguiente ensayo debe reconstruir la identidad bloqueada y repetir la comprobación en la instancia aislada. SSH 2222 agotó el tiempo de espera. La homologación en otro Windows sigue pendiente.

## B-050 · El actualizador histórico podía sobrescribir la configuración

En `2bf07c2`, elegir el archivo de configuración como salida del informe eliminaba su configuración de conexión. Se reprodujo con credenciales sintéticas y un esquema 5 en MariaDB aislada. `b4a49e9` exige una ruta nueva o un informe anterior de la base. Pendiente integración.

## Rendimiento de navegación · 2026-12-01

Los cambios rápidos de ruta aún pueden producir intervalos mayores de 25 ms. Para reproducir, abrir el staging con datos aislados y pulsar Recursos, APU, Proyectos y Vista general consecutivamente. Falta probar el escalado del sistema operativo de forma física y extender los diálogos animados compartidos a los formularios con overlays propios.

## Decisiones de homologación y distribución pendientes · 2026-12-03

Los PR #15 y #16 están integrados en main. Para declararlos comerciales falta verificar desde un segundo Windows el instalador de ese árbol, el backend compatible, sesión autenticada, permisos y rollback. Esta sesión no consultó la VPS. La auditoría de escritorio usa una API simulada, por lo que su resultado no acredita acceso comercial.

## Continuación del rol A · 2026-12-03

El PR #17 quedó integrado como f3ddaf6. La homologación comercial A-001 sigue dependiendo de un segundo Windows, el acceso privado del propietario y un candidato coordinado con B. A-002 cuenta con autorización de solo lectura. A-003 queda a la espera de confirmar el contrato de lectura y escritura con B-002; la propuesta consta en API-CONTRACT. El trabajo local de Richard permanece separado.

## B-024 · Copias parciales en el monitor de respaldos

En `820a365` un archivo vacío sin SHA-256 reemplazaba al último respaldo completo en el monitor. La comprobación actual conserva la última copia registrada con su huella válida. Probado con FastAPI y un respaldo generado por MariaDB 11.4.13 aislada.

## A-002 · acceso de solo lectura y vigencia TLS

El acceso SSH se recuperó con la IP autorizada. Una consulta posterior observó un certificado comercial válido hasta el 17 de diciembre de 2026 a las 04:52:25 UTC, posterior al certificado registrado el 10 de diciembre. Se debe mantener la vigilancia de la próxima renovación. La tarea `SEFEL-Backup` existente respalda `sefel_main`, no el esquema comercial activo `sefel_2_0_prod`. La programación de un respaldo comercial nativo, la retención y la copia externa requieren autorización y verificación de restauración. Ver evidencia sanitizada en PROGRESS.md.

## B-021 · Consistencia del respaldo MariaDB · 2026-12-04

En `820a365`, una transacción sobre un borrador sintético, confirmada entre la lectura de las partidas y la del encabezado, dejó ambos datos en estados diferentes dentro del mismo respaldo. La corrección usa un único snapshot y se prepara para revisión de A en `develop/backend-streaming-backup`.
## B-051 · Restauración de un respaldo con huella discrepante · 2026-12-04

El importador de la base `67e6f2b` admitía archivos SQLite válidos modificados después de publicar su huella y leía el WAL vecino aunque el archivo principal conservara el SHA-256 esperado. En `acf4344`, una huella publicada inválida o discrepante interrumpe la restauración y un WAL vecino queda fuera de la copia comprobada. Las dos regresiones se validaron con MariaDB 11.4.13 aislada. Pendiente de integración por PR.

## B-052 · Períodos incoherentes aceptados al importar · 2026-12-04

El ensayo en `488135a` confirmó cuatro casos aceptados por el importador que el servicio de emisión nunca genera. La corrección `8aacecf` los rechaza antes de crear tablas. El ensayo de MariaDB restauró el plazo de tres días del 28 de febrero al 1 de marzo de 2028 y recuperó el PDF original. Pendiente integración por PR.

## B-053 · Cotizaciones con unidades del catálogo CSV · 2026-12-04

El RPC de `4f8c2c7` devolvía 422 al registrar presentaciones en gramos para recursos en gramos y referencias en m³ para recursos en m3. El comparador manual también quedaba sin un grupo válido al recibir esas grafías de área o volumen. `3e20992` corrige ambos casos y mantiene el rechazo de unidades físicamente incompatibles. Validado en MariaDB aislada, con integración por PR pendiente.


## A-002 · Respaldo programado del esquema comercial

La tarea SEFEL-Backup respalda sefel_main. El proxy comercial utiliza el backend asociado a sefel_2_0_prod. Una copia comercial del 01-12-2026 se restauró de forma aislada con diez disparadores y sin PDF presentes. Se requiere autorización específica para configurar respaldo periódico del esquema activo y acordar retención y copia externa. Ver PROGRESS.md.
## B-054 · Autores homónimos en la bitácora · 2026-12-05

En `ddfb129`, dos observaciones de trabajadores distintos podían quedar con el mismo nombre visible como única atribución en la bitácora. La corrección `53a99b3` conserva la cuenta de quien escribe y el nombre visible original. La atribución también se conserva en respaldos nuevos restaurados en MariaDB. Los respaldos previos a la migración conservan nombre, texto y fecha, con cuenta desconocida.

## B-055 · Metadatos y fragmentos incoherentes en adjuntos · 2026-12-05

En `3029e8f`, una descarga permitía metadatos incoherentes o una secuencia incompleta con bytes intactos. La restauración también admitía nombres y tipos que discrepaban del archivo. La corrección `ccf9571` valida ambos casos sin cambiar los adjuntos correctos. Los ensayos usan archivos sintéticos en MariaDB aislada.

## B-056 · Artefactos de envío asociados a borradores · 2026-12-05

En `609add3` fue posible restaurar un PDF histórico bajo un borrador de revisión y crear el vínculo de obra durante la importación de un borrador. Un PDF superior a 20 MB falló durante el copiado de filas de MariaDB. La corrección `075325d` detiene esos casos antes de crear tablas y conserva los documentos válidos.

## B-057 · Unidades equivalentes tratadas como distintas al importar · 2026-12-05

Se reprodujeron en MariaDB el rechazo de una Partida m² vinculada a un APU m2, un duplicado de APU por esa diferencia y duplicados de Recursos por m3/m³. La corrección `9b14ac4` reconoce las grafías equivalentes y mantiene el rechazo de dimensiones incompatibles. Los casos pasaron en MariaDB aislada.

## B-058 · Confirmación de alta asociada a otro movimiento · 2026-12-05

En `4f4e5f1` se reprodujo la recuperación de un ID erróneo y la importación de confirmaciones cruzadas en MariaDB aislada. `2eb30b4` exige que los datos registrados correspondan a la huella original. La restauración interrumpe el proceso antes de crear tablas o publicar el informe si existe una discrepancia.

## B-059 · Revisiones incompatibles admitidas en una restauración · 2026-12-05

Un respaldo podía restaurar revisiones que el flujo activo rechaza, incluida una aprobación realizada por quien creó el gasto. Se reprodujeron cuatro casos en MariaDB. La corrección `94bebf4` identifica esas inconsistencias antes de crear tablas o emitir el informe de restauración.

## B-060 · Confirmaciones financieras incluidas en la descarga empresarial · 2026-12-05

El RPC `backup` entregaba dos confirmaciones técnicas en un respaldo empresarial sintético del que se habían retirado los usuarios. La corrección `b6486dd` excluye esas filas y verifica que sus huellas también se eliminen de los bytes compactados. La restauración ensayada conservó los importes y vínculos de los movimientos.

## B-061 · Sesión que pierde vigencia durante una espera · 2026-12-05

La prueba controlada de sesión sobre `8602f1d` devolvía 200 en cuatro casos de inactividad o revocación durante la espera, con y sin actividad declarada. `820374e` verifica la vigencia al abrir el almacén y rechaza esos casos con 401 sin prolongar la sesión. La regresión cubre el estado de sesión antes y después de la solicitud.

## B-062 · Entradas de bitácora incompletas en una restauración · 2026-12-05

La integridad SQLite no verificaba una observación de solo espacios, una fecha inexistente ni un responsable vacío. La regresión de MariaDB demuestra el rechazo temprano y verifica el destino vacío. El informe del intento queda sin publicar.

## B-063 · Costo o proveedor histórico ajeno a la oferta elegida · 2026-12-05

La integridad estructural de SQLite aceptaba un importe cambiado o el ID válido de otro proveedor. La regresión prueba el rechazo antes de crear tablas o publicar el informe y comprueba los mismos importes y PDF en una vuelta completa válida.

## B-064 · Diagnóstico limpio para un plazo de cotización inválido · 2026-12-05

El diagnóstico anterior examinaba los períodos históricos y podía omitir la configuración. La regresión muestra que una fuente sintética con integridad SQLite correcta requiere corregir el plazo antes de restaurarla. La huella permanece igual durante la auditoría.

## B-065 · Cantidades históricas aplicadas a otra unidad · 2026-12-05

El RPC devolvía éxito cuando una partida había cambiado de unidad desde la emisión. La regresión conserva el historial del emitido y comprueba que el error no aumenta el número de presupuestos ni la revisión global.

## B-066 · Confirmación con un catálogo asociado distinto · 2026-12-05

La regresión reproduce una confirmación XLSX después de cambiar el precio del recurso y una confirmación CSV después de cambiar el consumo de un APU. El resumen anterior deja de ser válido en ambos casos. El lote puede importarse después de generar una nueva vista previa.

## Recuperación y bloqueo de cuenta

Un cambio de contraseña mediante código no elimina un bloqueo vigente; el mismo campo representa bloqueos por intentos y administrativos. Si el bloqueo persiste, Administración debe revisarlo y desbloquearlo cuando corresponda. Diferenciar ambos tipos requiere una migración segura.
## B-074 · Sodimac en vivo

El portal oficial de [Seller Center](https://developers.falabella.com/docs/getting-started) ofrece integración del catálogo de vendedores. La cotización manual está disponible en [Sodimac Empresas](https://empresas.sodimac.cl/sodimac-cl/myaccount/content/termsandconditions/). Falta una fuente autorizada para consultar en el backend los precios vigentes de venta al público. B documentó el contrato de búsqueda sobre referencias registradas, comparación y aplicación autorizada. SEFEL y Sodimac deben acordar acceso y condiciones antes de habilitar actualización automatizada. Seguimiento en [#54](https://github.com/bastiiiuuu/SEFEL/issues/54).
