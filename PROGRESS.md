## A-002 · Recuperación comercial y respaldo periódico · 2026-12-14

Con autorización del propietario se generó un respaldo nativo del esquema comercial y se restauró en una instancia MariaDB aislada sin red. Coincidieron metadatos, 24 tablas, diez disparadores, recuentos, huellas de filas y claves foráneas; una emisión sintética verificó el rechazo de cambios posteriores. La copia no contenía PDF históricos, por lo que su recuperación sigue pendiente. Se programó un respaldo diario a las 03:30; la primera ejecución terminó correctamente y verifica espacio, SHA-256 y resultado. No existe eliminación automática ni copia fuera de la VPS configurada. La cuenta de respaldo dispone de privilegios TRIGGER y EVENT, por lo que requiere revisión de mínimo privilegio. Pendientes: retención y almacenamiento externo, alertas, autenticación restaurada y renovación real del certificado. Evidencia detallada privada en `%LOCALAPPDATA%/SEFEL/restore-native-20261214/evidencia.json`.

## Legibilidad APU y temas · 2026-12-15

Rama `fix/legibilidad-temas`. El panel APU emplea superficie semántica y presenta subtotales de costo unitario sin redondear a centavos. El gráfico muestra categorías y total con Decimal. Los tokens Atelier reutilizan el sistema global y las gráficas responden al cambio del tema del sistema. TypeScript y ESLint aprobados. Vitest: 127 pruebas aprobadas. En WebView2 conectado a MariaDB aislada se observó el valor $ 0,0049000049 en ambos temas a 1366 × 768 y 1920 × 1080. Las capturas privadas están en `%LOCALAPPDATA%/SEFEL/evidencia-legibilidad`. La compilación y las capturas preceden el último ajuste de texto auxiliar en APU. Pendiente: nueva compilación y verificación visual, contraste integral, portales, escalado Windows 100/125 %, tablas y módulos restantes, regresión y revisión de integración. No se acredita WCAG AA global.

## B-073 · Consulta de pagos por compromiso · 2026-12-13

El listado carga los pagos de todos los compromisos de una obra en una consulta y conserva el cálculo decimal y las reglas de reconocimiento vigentes. La prueba comprueba la suma, el aislamiento entre proyectos y el número de consultas. Pasaron 59 pruebas de gastos, idempotencia financiera, costos y concurrencia de presupuestos con MariaDB 11.4.13 aislada. Pendientes CI y revisión técnica.

En `26d4f1a`, sobre `main` en `411ac16` con la migración 015, se compararon 120 compromisos y 360 pagos sintéticos con la implementación anterior. Los resultados completos coincidieron y las consultas de pagos bajaron de 120 a una. En 12 recorridos alternados sobre MariaDB 11.4.13 local, la mediana pasó de 64,7 a 10,8 ms.
Al integrar `main` en `d460190`, pasaron 27 pruebas de revisión de gastos, pagos e idempotencia financiera en `e41e8b1` con SQLite y MariaDB 11.4.13 aislada. Incluyen la lectura agrupada, los saldos exactos y el aislamiento por obra.

La simulación de B-073 en `1d1ea4f` con el candidato de catálogos en `296e01f` detectó un cruce de seguimiento en PROGRESS.md. El árbol combinado `cc1ee7a` aprobó nueve pruebas de pagos, catálogos, adjuntos, historiales y ofertas con MariaDB 11.4.13 y SQLite. Se verificaron el total exacto de compromisos, el aislamiento entre obras y una sola consulta de pagos. Al preparar la integración se volverá a comprobar el SHA vigente.

B-073 se integró en [#177](https://github.com/bastiiiuuu/SEFEL/pull/177). En `main` (`ce8c84e`) el CI con MariaDB comprobó una sola consulta de pagos por proyecto y saldos exactos para compromisos abiertos y cerrados, con pagos pendientes, rechazados, anulados y de otras obras excluidos. También aprobó la igualdad entre el panel agrupado y los importes de cada obra autorizada. [Backend CI](https://github.com/bastiiiuuu/SEFEL/actions/runs/50224964633).

## A-002 · CI del monitoreo nativo · 2026-12-14

El workflow Backend CI manual para `df7952d` terminó correctamente con MariaDB 11.4 en GitHub Actions (ejecución 49429964524). La comprobación de enlaces simbólicos de volcado y marca también pasó en Linux aislado. Falta integrar la rama y homologar en el servidor; no se ha desplegado.

## A-002 · Autorización de monitoreo nativo · 2026-12-14

Una API local conectada a MariaDB 11.4.14 aislada identificó un volcado nativo sintético con marca. Las pruebas con sesiones sintéticas confirman que perfiles comerciales sin permiso reciben 403. Se reconoció además un volcado sintético generado por mariadb-dump real. La marca solo acredita presencia, no integridad ni restauración. Pendientes CI, permisos del servicio y despliegue autorizado.

## A-002 · Monitoreo de respaldo nativo · 2026-12-14

El candidato reconoce volcados nativos MariaDB publicados con una marca SHA-256 bien formada, además de los respaldos SQLite existentes. Las pruebas locales rechazan copias parciales y marcas inválidas. La métrica informa la presencia de la marca: no calcula la huella ni demuestra restauración. Falta validar con MariaDB aislada, permisos del servicio, CI y despliegue autorizado; no se modificó la VPS.


## Regresión automatizada del transporte HTTP · 2026-12-14

Las pruebas de backend incluyen ahora transferencias fragmentadas por TCP local con Uvicorn y MariaDB 11.4.13 aislada. Los catálogos aceptan 1 048 576 bytes. Documentos y comprobantes aceptan 10 000 000 bytes y conservan el contenido y su SHA-256. Un byte adicional devuelve 413 y conserva la revisión. Pasaron estos dos casos y las dos regresiones vecinas de integridad económica y permisos. A coordina las pruebas de proxy y cliente en #98 y #57.

## Importación de catálogos por HTTP · 2026-12-13

En `6a6c1b3`, sobre `main` en `411ac16`, pasaron 22 pruebas regulares con SQLite y MariaDB 11.4.13 aislada. Una prueba adicional sobre TCP local confirmó un CSV de 1 048 576 bytes con 16 recursos. Se vinculó uno de ellos a un APU desde XLSX y luego a una partida CSV con costo exacto `1.0625085`. La vista previa y la confirmación devolvieron HTTP 413 al superar el límite en un byte. Una confirmación con el contenido cambiado devolvió 422 y conservó el catálogo y su revisión. Un reintento con revisión obsoleta devolvió 409. A coordina la verificación del proxy y del cliente nativo en [#98](https://github.com/bastiiiuuu/SEFEL/issues/98).

## Comprobantes y documentos por HTTP · 2026-12-13

En `2ad1b6d`, sobre `main` en `411ac16`, pasaron 20 pruebas de adjuntos, permisos y restauración con SQLite y MariaDB 11.4.13 aislada. Una prueba adicional por TCP local con Uvicorn y MariaDB transmitió por fragmentos un PNG de 10 000 000 bytes a cada colección. Las dos descargas coincidieron byte por byte y por SHA-256. Añadir un byte devolvió HTTP 413 y conservó el listado y su revisión. La comprobación del límite en el proxy y la homologación del cliente corresponden a A en [#57](https://github.com/bastiiiuuu/SEFEL/issues/57).

## Historial de bitácora y avance físico · 2026-12-13

La API aplica a ambos historiales el rango de un identificador positivo de 64 bits y devuelve 422 ante un cursor inválido. Se comprobó el límite superior admitido, el rechazo del siguiente valor, la paginación y el alcance por proyecto. Pasaron 28 pruebas de dominio, API y restauración en `2315f92` con SQLite y MariaDB 11.4.13 aislada, sobre `main` en `411ac16` con la migración 015.
## B-016 · Ofertas y referencias con MariaDB aislada · 2026-12-14

Tras resolver la integración con main, pasaron 15 pruebas de ofertas y referencias contra MariaDB 11.4.14 aislada, dos pruebas dirigidas de API y TypeScript y ESLint. Falta CI y homologación comercial.

## B-016 · Ofertas y búsqueda integradas localmente · 2026-12-13

Se integró la búsqueda autorizada con la comparación de ofertas. Pasaron TypeScript, 113 pruebas Vitest, 17 pruebas de búsqueda y ofertas con MariaDB aislada y las dos pruebas API de autorización. La revisión humana anterior sigue abierta; falta CI y homologación.

## B-016 · Integración de ofertas · 2026-12-13

Se conservaron las condiciones de oferta y los cambios de main para revisiones y avance físico al resolver conflictos. TypeScript, ESLint y 106 pruebas Vitest aprobaron; 48 pruebas de backend se ejecutaron con MariaDB aislada, con un fallo inicial por arranque del servidor que pasó al repetirlo. Continúan la regresión visual, CI y la revisión solicitada; no se modificó producción.

## B-016 · Condiciones de oferta · 2026-12-12

La revisión solicitó mostrar las condiciones declaradas al comparar. La tarjeta las presenta y la regresión Playwright las comprueba antes de aplicar un precio. La revisión conserva su estado hasta que quien la emitió la resuelva; no se modificó producción.

## B-016 · Ofertas de proveedores · 2026-12-12

En `develop/comparacion-ofertas` se habilitan las operaciones RPC ya existentes; una prueba API SQLite verifica roles, revisión obsoleta y selección con precio anterior esperado. Pasaron 59 pruebas combinadas de backend con MariaDB aislada y la regresión Playwright verificó la selección explícita tras consultar el impacto. WebView2 mostró el impacto antes de aplicar una oferta y exigió revisión ante una respuesta incierta, con API sintética. Quedan CI y homologación comercial. No se activó extracción externa ni se modificó producción.

## H09 · Regresión con MariaDB aislada · 2026-12-14

Pasaron 14 pruebas `MariaBudgetConcurrencyTests` contra MariaDB 11.4.14 local y aislada, utilizando esquemas y datos sintéticos. Las excepciones de almacenamiento registradas pertenecen a casos de fallo simulado y la suite terminó en OK. Esta evidencia cubre backend; no sustituye las pruebas de dos clientes nativos ni la homologación comercial.

## A-002 · Regresión del candidato de respaldo · 2026-12-14

Con la última corrección local pasaron 25 pruebas Windows (una omitida por permisos de enlace simbólico). Se repitió la generación de un volcado sintético real contra MariaDB 11.4.14 aislada y su SHA-256 coincidió. La recuperación del volcado anterior fue probada en otra instancia aislada; aún faltan CI y homologación del candidato actual antes de desplegarlo.

## A-002 · Protección contra enlaces duros · 2026-12-14

Una prueba reprodujo que el candidato escribía en un archivo con varios enlaces duros. La envoltura local ahora verifica que el registro tenga un único enlace antes de abrirlo y rechaza un estado no verificable. Pasaron 23 pruebas, con una omisión por permisos de creación de enlaces simbólicos. Esta corrección no está desplegada en la VPS y queda pendiente de CI y homologación.

## A-002 · Permisos del registro de respaldo · 2026-12-14

La suite local rechazó un destino con permisos heredables de creador antes de iniciar el cliente o crear el registro. Se añadió una prueba de rechazo de enlace en el registro, omitida localmente porque Windows no permite crear el enlace con esta cuenta; CI debe acreditarla en un entorno que lo permita. El candidato sigue sin desplegar.

## A-002 · Restauración del respaldo programado sintético · 2026-12-14

Se verificó la huella del volcado producido por el candidato y se importó en una segunda instancia MariaDB 11.4.14 aislada en loopback. La fila sintética restaurada coincidió. Este ensayo verifica el mecanismo con una tabla sintética; no sustituye la restauración comercial completa ni prueba PDF o disparadores adicionales. El candidato permanece sin desplegar y pendiente de CI.

## A-002 · Respaldo programado con MariaDB aislada · 2026-12-14

El candidato local generó un volcado real de datos sintéticos con MariaDB 11.4.14 independiente en loopback. La huella SHA-256 coincidió y el archivo incluyó los datos ensayados. Las pruebas de errores de ACL, espacio, esquema y publicación usan dobles; falta restaurar este nuevo volcado y acreditar CI. El candidato no se ha desplegado en producción.

## A-002 · Preparación reproducible del respaldo programado · 2026-12-14

Se preparó en una rama local una envoltura parametrizada que comprueba ACL, esquema permitido y espacio antes de consultar o respaldar. Diecinueve pruebas Windows aprobaron, incluidas fallas de permisos, esquema ajeno, falta de espacio y error de publicación; una prueba combinó la envoltura con el publicador real y clientes simulados. Se añadió su ejecución a CI. La herramienta es un candidato local: no se ha desplegado ni sustituye la tarea actualmente instalada en la VPS. Requiere CI, revisión e integración.

## Restauración del historial financiero y de obra · 2026-12-13

La regresión de respaldo programado restaura el mismo proyecto en otra base MariaDB y coteja el saldo exacto del compromiso, los estados de revisión de gastos, los bytes del comprobante y del PDF emitido, la bitácora y el avance físico. Pasaron 24 pruebas de gastos y migración con SQLite y MariaDB 11.4.13 aislada.

## B-071 · Limpieza de esquemas de recuperación · 2026-12-13

Los ensayos de restauración, revocación de sesiones y actualización histórica registran la limpieza inmediatamente después de crear cada esquema local. Se usa el control de nombre exacto del verificador existente. Pasaron 16 pruebas con MariaDB 11.4.13 aislada. El inventario final tenía cero esquemas creados directamente por estas familias de pruebas.

Los ensayos de provisión registran la limpieza después de crear el destino y retiran las cuentas de ejecución derivadas de ese esquema. Una interrupción de la importación comprobó que se retira el destino parcial y se conserva otro esquema de ensayo. Pasaron 17 pruebas con MariaDB 11.4.13 aislada. El inventario final confirmó cero esquemas y cero cuentas de ejecución de los ensayos cubiertos.

En `a309adc`, se ejecutaron 446 pruebas de backend con MariaDB 11.4.13 aislada. En Windows aprobaron 445 y se omitió por permisos el caso de enlaces simbólicos que aprobó en Linux. Coincidieron los inventarios de esquemas y cuentas antes y después. Se conservó el esquema de control con su fila y la regresión comprobó que una importación interrumpida limpia su esquema parcial. [Evidencia](https://github.com/bastiiiuuu/SEFEL/pull/173#issuecomment-7828892597) · [Backend CI](https://github.com/bastiiiuuu/SEFEL/actions/runs/50121504570).

## Regresiones de backend integradas · 2026-12-18

Se cerraron los criterios técnicos de B-010, B-031, B-035, B-037, B-038, B-042 y B-045 en `ce8c84e`. Los siete commits históricos son ancestros del candidato validado. El CI confirmó la migración de sesiones y, en MariaDB, el rechazo de entradas numéricas inválidas, el diagnóstico de importaciones, el precio histórico al editar revisiones y la confirmación del envío sin duplicar la obra. [Backend CI](https://github.com/bastiiiuuu/SEFEL/actions/runs/50224964633).

## Dependencias de homologación del cliente · 2026-12-18

En `ce8c84e` aprobaron las regresiones de backend para inventario de sesiones, duplicación, ofertas manuales, reintentos financieros, monitoreo, confirmación de importación y búsqueda entre categorías. B-011 y B-019 completaron su criterio técnico; sus recorridos comerciales siguen en A-009 y A-010. El tablero registra la evidencia y el criterio pendiente de A en B-009, B-016, B-024, B-066 y B-070. [Backend CI](https://github.com/bastiiiuuu/SEFEL/actions/runs/50224964633).

## Trazabilidad y costo unitario exacto · 2026-12-18

Se actualizó la trazabilidad de los requisitos 02, 07, 17, 18 y 35 (B-034) con los ensayos de dominio y de API integrados y los pendientes de A y B. Para B-025, la regresión de MariaDB confirmó el costo unitario exacto tras la migración 012, y el PDF y los importes se conservaron al restaurar. [Backend CI de `ce8c84e`](https://github.com/bastiiiuuu/SEFEL/actions/runs/50224964633).

## Respaldo y restauración · cierre técnico en MariaDB · 2026-12-18

El CI de `ce8c84e` acreditó B-026, B-027, B-039, B-041, B-046, B-048 y B-050. Se comprobó la conservación de copias e informes previos, la validación de adjuntos y emitidos antes de DDL, la lectura incremental, el bloqueo de publicación ante tablas desconocidas y el reintento tras un origen rechazado. Los commits históricos están integrados en `main` y la homologación comercial sigue a cargo de A en A-002. [Backend CI](https://github.com/bastiiiuuu/SEFEL/actions/runs/50224964633).

## Respaldo y avance físico · 2026-12-13

Se sincronizó `develop/backend-backup-integrity` con `main` en `411ac16`, que incorpora [#158](https://github.com/bastiiiuuu/SEFEL/pull/158) y la migración 015. La preparación de copias anteriores a 015, la publicación programada y la restauración comparten la validación de dominio. Pasaron 14 pruebas dirigidas en `8b75d9d` con MariaDB 11.4.13 aislada, incluidas la conservación de la última copia ante un avance inválido y la restauración de la migración 013 sin códigos pendientes. La homologación comercial sigue a cargo de A.

## Restauración de revisiones y vigencias · 2026-12-13

En `f29b502`, sobre `main` en `411ac16` con la migración 015, pasaron 36 pruebas de vigencia, revisiones e integridad de emitidos con SQLite y MariaDB 11.4.13 aislada. Al importar la copia lógica en otro esquema MariaDB, se conservaron los tres PDF, los importes, el historial y la obra. El 29 de febrero de 2028, el original seguía próximo a vencer y su revisión ya estaba vencida. La cotización histórica conservó el estado `sin_vigencia_registrada`. Quedan el traspaso a obra en [#51](https://github.com/bastiiiuuu/SEFEL/issues/51) y el acuerdo de vigencia en [#55](https://github.com/bastiiiuuu/SEFEL/issues/55).

## B-017 · Suite de vigencia individual · 2026-12-14

Tras integrar el candidato local con main aprobaron 126 pruebas Vitest. La consulta individual también se verificó previamente en WebView2 con FastAPI y MariaDB aisladas. Pendientes CI y homologación comercial.

## B-017 · Vigencia individual en WebView2 · 2026-12-14

El ejecutable staging consultó una cotización sintética vencida con fecha explícita contra FastAPI y MariaDB aisladas y mostró el estado y fecha esperados. Evidencia privada en `%LOCALAPPDATA%/SEFEL/reference-native-current.txt`. Falta CI, integración y homologación comercial.

## B-017 · Estado individual de vigencia · 2026-12-13

Se preparó la consulta explícita del estado de una cotización emitida, incluida la distinción de documentos sin vigencia registrada. Pasaron seis pruebas de interfaz, TypeScript y ESLint. Depende de integrar el PR #164 y requiere comprobación nativa y homologación; no se modifica el documento.

## D-01 y H09 · Ensayo integrado · 2026-12-13

Pasaron 34 pruebas de estabilización, costo unitario exacto, concurrencia y formato documental con SQLite y MariaDB 11.4 aisladas sobre el candidato de consulta de vigencias. No sustituyen la homologación del ejecutable y los dos equipos comerciales.

## B-017 · Consulta nativa de vencimientos · 2026-12-13

WebView2 consultó una cotización sintética emitida con fecha y margen explícitos contra FastAPI y MariaDB aisladas y mostró el vencimiento esperado. Evidencia privada en `%LOCALAPPDATA%/SEFEL/reference-native-current.txt`. Falta CI, integración y homologación comercial.

## B-017 · Consulta de vencimientos · 2026-12-13

Presupuestos incorpora consulta explícita por fecha y margen; cambiar el filtro oculta resultados anteriores y las fallas no muestran datos obsoletos. Pasaron dos pruebas de interfaz, TypeScript y ESLint. La emisión con vigencia y las reglas de vencimiento no fueron modificadas; faltan validación nativa, CI y homologación.

## B-017 · Lecturas de vigencia por API · 2026-12-13

Se habilitaron consultas existentes de vigencia y próximos vencimientos mediante RPC, sin habilitar cambios ni definir efectos empresariales del vencimiento. Once pruebas SQLite y MariaDB aislada verificaron fechas, roles, PDF histórico y acceso HTTP; faltan interfaz, CI y homologación.

## B-071 · Suite integrada · 2026-12-13

Después de integrar main localmente, aprobaron 189 pruebas de recuperación, concurrencia, documentos, precios y limpieza con SQLite y MariaDB 11.4 aisladas. Esta ejecución no equivale a una restauración comercial; otras familias de esquemas de prueba siguen pendientes.

## B-071 · Migración de historial de precios · 2026-12-13

El ensayo registra la limpieza de cada esquema solo después de crearlo. Dos pruebas con MariaDB aislada aprobaron y la comparación de inventario confirmó que no se alteraron esquemas anteriores ni quedaron nuevos de estas dos familias.

## B-071 · Inventario de ensayo · 2026-12-13

Se comparó el inventario antes y después de nueve pruebas de referencias, vigencia, importación y precisión económica con MariaDB aislada: se conservaron los esquemas existentes y no quedaron esquemas nuevos de esas familias. Las nueve pruebas aprobaron.

## B-071 · Ensayos de precios y cotizaciones · 2026-12-13

Se añadió limpieza a las pruebas de referencias, vigencia, importación de recursos y precisión unitaria. Pasaron 44 pruebas con SQLite y MariaDB aislada. Se observó un esquema de referencias preexistente; no se eliminó ni se atribuye a esta ejecución. Falta comprobar el inventario antes y después de una repetición controlada.

## B-071 · Identidad y recuperación · 2026-12-13

Se añadió limpieza local a seis familias de pruebas de trabajadores, monitoreo, rendimiento, recuperación de acceso, documentos emitidos y disparadores. Siete pruebas seleccionadas aprobaron en MariaDB 11.4 aislada y no dejaron esquemas nuevos de esas familias. Continúan pendientes las demás familias y CI.

## B-071 · Ensayos financieros · 2026-12-13

Se amplió la limpieza local a concurrencia, revisiones, idempotencia, catálogo, gastos y comprobantes. Pasaron 113 pruebas SQLite y MariaDB 11.4 aislada; las seis familias no dejaron esquemas nuevos. Las demás familias siguen pendientes y no se borraron esquemas previos.

## B-071 · Limpieza de esquemas de ensayo · 2026-12-13

Las pruebas de bitácora, ofertas y respaldos registran la eliminación del esquema exacto que crean, solo en 127.0.0.1 y con identificador aleatorio validado. Pasaron 37 pruebas con MariaDB aislada y no quedaron esquemas de esas tres familias. Otras familias todavía necesitan limpieza; no se eliminaron esquemas preexistentes.

## Recuperación · repetición con disparadores · 2026-12-13

El test nativo de disparadores, definidor bloqueado y permisos directos aprobó en una instancia MariaDB 11.4 aislada nueva. No se ha demostrado la causa del timeout en la instancia anterior. La prueba usa datos sintéticos y no acredita la restauración comercial ni los PDF históricos.

## Recuperación · revisión integrada · 2026-12-13

Se cotejaron los commits históricos con main `77fa926b91f4` y se corrigieron estados de integración sin declarar homologación. En MariaDB 11.4 aislada pasaron 23 de 24 pruebas de respaldo y restauración; la consulta de disparadores del ensayo nativo excedió el tiempo de lectura. La instancia de ensayo acumulaba 596 esquemas; se requiere un ensayo limpio para determinar la causa y acreditar los disparadores. Un fallo inicial por dependencia PDF incompatible se resolvió usando las dependencias locales del proyecto. No se intervino producción.
## B-070 · Contactos en búsqueda · 2026-12-13

La regresión de reparto también verifica contactos comerciales junto con recursos, presupuestos y proyectos, y conserva el alcance de Terreno. Pasaron siete pruebas de búsqueda y API con SQLite y MariaDB 11.4 aisladas. Pendientes CI e integración.

## B-070 · Búsqueda entre categorías · 2026-12-13

Se reprodujo que veinte recursos impedían encontrar proyectos autorizados. Los resultados alternan categorías dentro del límite existente y mantienen el filtro por asignación. Pasaron siete pruebas SQLite, MariaDB aislada y API; falta CI y homologación.
## B-072 · Impacto en WebView2 · 2026-12-13

La compilación nativa de staging consultó el impacto de una referencia existente mediante FastAPI y MariaDB aisladas. WebView2 mostró el precio actual y el resultado; la base conservó una referencia y el precio maestro. Evidencia privada: `%LOCALAPPDATA%/SEFEL/reference-native-current.txt`. Pendientes CI, integración y homologación comercial.

## B-072 · Impacto de referencias · 2026-12-13

La interfaz consulta el cálculo existente de la API y muestra precios, APU y borradores autorizados sin modificarlos. Pasaron siete pruebas específicas de interfaz, TypeScript y ESLint. Falta validación nativa del nuevo panel e integración; no se modificó producción.

## B-072 · Registro nativo de referencia · 2026-12-13

Una compilación Tauri de staging registró y consultó una referencia desde WebView2 contra FastAPI y MariaDB 11.4 aisladas. La base contenía una sola referencia y conservó el precio maestro. La regresión visual también pasó. Evidencia privada: `%LOCALAPPDATA%/SEFEL/reference-native-current.txt`. La prueba usa datos sintéticos; falta integración y homologación comercial.

## B-072 · Registro de referencias · 2026-12-13

El cliente permite a perfiles con permiso de catálogo registrar referencias mediante el contrato existente, con revisión explícita y bloqueo de reintento incierto hasta revisar el historial. Las URL y unidades siguen sujetas a validación del backend. Pasaron 119 pruebas Vitest, TypeScript y ESLint; pendiente validación WebView2 y homologación. No se modificó producción.

## B-072 · Consulta de referencias · 2026-12-13

Recursos muestra observaciones externas autorizadas por recurso, con fuente, fecha, presentación y precio normalizado, sin modificar precios aprobados. Pasaron dos pruebas de interfaz, TypeScript, ESLint y 14 pruebas de backend SQLite/MariaDB aislada. Falta comprobar WebView2 y completar registro y trazabilidad del historial comercial.

En `main` (`ce8c84e`), con [#152](https://github.com/bastiiiuuu/SEFEL/pull/152) integrado, aprobaron tres casos de `PriceReferences.test.tsx` y las regresiones de API, normalización, historial e impacto sobre MariaDB. B validó el contrato técnico del historial. A mantiene la homologación comercial. La consulta en vivo de Sodimac y sus condiciones se acuerdan en [#54](https://github.com/bastiiiuuu/SEFEL/issues/54). [Frontend CI](https://github.com/bastiiiuuu/SEFEL/actions/runs/50224964639) · [Backend CI](https://github.com/bastiiiuuu/SEFEL/actions/runs/50224964633).

## H09 · Cabecera y huella concurrentes · 2026-12-12

Una segunda prueba MariaDB modifica externamente la cabecera durante la lectura y verifica que respuesta y huella pertenecen a la misma instantánea; una consulta posterior refleja el cambio. Pasaron 19 pruebas de revisiones en SQLite y MariaDB aislada. Pendientes CI e integración.

## H09 · Lectura consistente entre procesos · 2026-12-12

El servidor obtiene cabecera, líneas y huella en una lectura transaccional consistente y calcula el total desde esas mismas líneas. Una prueba MariaDB intercaló una escritura externa entre lecturas y comprobó que valor y huella permanecen vinculados; la consulta siguiente refleja el cambio. Pasaron 61 pruebas de API y concurrencia con MariaDB aislada. Falta CI y homologación comercial.

## H09 · Reapertura del mismo presupuesto · 2026-12-12

Las recargas pendientes se identifican también por la generación de selección, para que una respuesta tardía de una apertura anterior no afecte al volver a abrir el mismo presupuesto. La regresión reproduce el fallo tardío. Pasaron TypeScript, ESLint y 97 pruebas Vitest. Pendientes integración y homologación comercial.

## H09 · Respuesta tardía al cerrar presupuesto · 2026-12-12

Una recarga pendiente se ignora si el presupuesto se cerró o cambió antes de que terminara. La regresión reproduce un fallo tardío tras cerrar el detalle. Pasaron TypeScript, ESLint y 96 pruebas Vitest. Pendientes integración y homologación comercial.

## H09 · Bloqueo ante respuestas intermedias incoherentes · 2026-12-12

El bloqueo de una recarga fallida persiste aunque lleguen primero respuestas de distinta revisión y luego datos coherentes de fondo; solo una reconciliación explícita lo libera. Pasaron TypeScript, ESLint y 95 pruebas Vitest. Pendientes integración y homologación comercial.

## H09 · Bloqueo persistente de recarga fallida · 2026-12-12

Una actualización en segundo plano podía retirar el bloqueo de una recarga fallida sin una reconciliación explícita. El gestor mantiene el bloqueo hasta reconciliar y una regresión comprueba ambos estados. Pasaron TypeScript, ESLint y 95 pruebas Vitest. Pendientes integración y homologación comercial.

## H09 · Validación de acciones con total desincronizado · 2026-12-12

Las acciones de partidas, cubicación y emisión comprueban el total antes de enviar además de deshabilitar los controles visuales. Pasaron TypeScript, ESLint y 94 pruebas Vitest. Pendientes integración y homologación comercial.

## H09 · Cabecera en edición · 2026-12-12

Si el total cambia de revisión mientras se edita una cabecera, el botón de guardar queda deshabilitado y los cambios locales se conservan. Pasaron TypeScript, ESLint y 94 pruebas Vitest. Pendientes integración y homologación comercial.

## H09 · Confirmación con total vigente · 2026-12-12

La edición de cabecera y la confirmación de emisión comprueban la revisión actual del total, incluso si cambia mientras el diálogo está abierto. Una prueba verifica que no se envía la emisión ante ese cambio. Pasaron TypeScript, ESLint y 93 pruebas Vitest. Pendientes integración y homologación comercial.

## H09 · Comprobación defensiva del total · 2026-12-12

La edición de cabecera verifica también el bloqueo por total desincronizado, y la reconciliación rechaza respuestas de total sin valor. Pasaron TypeScript, ESLint y 92 pruebas Vitest. Pendientes integración y homologación comercial.

## H09 · Revisión del total · 2026-12-12

El RPC `total` incorpora la misma huella de revisión que cabecera y líneas. El cliente bloquea escrituras y conserva cambios cuando las tres respuestas no coinciden. Pasaron 92 pruebas Vitest, 60 de API y concurrencia con MariaDB aislada y un caso adicional de API MariaDB con las tres cabeceras. La regresión de interfaz aprobó y dos clientes WebView2 con cuentas independientes verificaron el conflicto 409 contra FastAPI y MariaDB aislados. Se requiere desplegar conjuntamente cliente y servidor compatibles y homologar.

## H09 · Fallo de consulta del total · 2026-12-12

Se detectó que una recarga del total fallida no impedía completar la reconciliación. Ahora conserva la cubicación local y mantiene bloqueadas las escrituras; también bloquea escrituras consecutivas si falla tras guardar. Pasaron TypeScript, ESLint y 90 pruebas Vitest. El total todavía se consulta por separado y esta comprobación no acredita por sí sola una revisión común del total. Pendientes integración y homologación.

## H09 · Conservación ante recarga fallida · 2026-12-12

Se corrigió la pérdida de la cubicación local cuando falla la recarga posterior a un conflicto. El cliente conserva el formulario y mantiene bloqueadas las escrituras hasta recibir una fotografía coherente; una recarga exitosa permite descartar expresamente el cambio anterior. Pasaron ESLint, TypeScript y 88 pruebas Vitest, incluidos ambos casos de recarga. Dos cuentas y clientes WebView2 contra MariaDB aislada confirmaron que una caída del servidor tras el conflicto conserva la cubicación y bloquea la escritura. Pendientes CI e integración.

## H09 · Emisión simultánea con dos cuentas · 2026-12-12

Dos clientes nativos con cuentas sintéticas independientes intentaron emitir el mismo presupuesto en FastAPI y MariaDB aislados. Una ventana confirmó la emisión y la otra mostró el conflicto; el middleware temporal registró HTTP 409 y el PDF se recuperó correctamente. La ejecución utilizó un solo computador y no sustituye la homologación física en equipos separados.

## H09 · Dos cuentas y respuesta HTTP · 2026-12-12

Con dos cuentas sintéticas autorizadas, dos procesos WebView2 y MariaDB aislada se repitió la edición concurrente. Un middleware temporal de laboratorio registró la respuesta HTTP 409 sin contenido privado; el segundo cliente conservó la cantidad local y la base mantuvo el primer cambio. Ambos clientes corrieron en un solo computador; falta la prueba física desde equipos distintos.

## H09 · Dos clientes nativos aislados · 2026-12-12

Dos procesos Tauri/WebView2 con perfiles y sesiones independientes de una misma cuenta editaron un borrador en FastAPI y MariaDB 11.4 aislados. A guardó cantidad 101; B intentó guardar 102, vio el diálogo de conflicto y conservó 102 en el formulario; la base conservó 101. El transporte HTTP nativo no fue observado directamente por Playwright, por lo que este ensayo no acredita por sí solo el código de respuesta. Un segundo ensayo inició la emisión desde ambas ventanas: una mostró éxito, la otra el diálogo de conflicto, y el documento emitido y su PDF se recuperaron desde MariaDB. Son sesiones de la misma cuenta en un computador; Playwright no observó directamente el transporte HTTP nativo. No sustituye la prueba física en dos computadores ni demuestra por sí solo el código HTTP.

## Revisiones de presupuesto · candidato local · 2026-12-12

En `develop/revisiones-presupuesto` se habilitan los RPC de creación e historial sobre la lógica existente. La interfaz permite crear un borrador desde un emitido conservando sus precios y el control de respuestas inciertas. Pasaron 31 pruebas de dominio y API con MariaDB aislada y 13 pruebas del diálogo, incluidos el bloqueo persistente tras una respuesta incierta y el rechazo de una revisión obsoleta. La regresión Playwright comprobó el historial. WebView2 verificó la creación vinculada contra FastAPI y MariaDB 11.4 aislada, conservando el precio y los bytes del PDF original; el historial también se comprobó con API sintética. Las pruebas de API con SQLite y MariaDB aislada verificaron acceso, conflicto 409 y conservación del PDF emitido. Faltan integración, decisión sobre traspaso a obra y homologación. No se modificó producción.

## B-013 · Bitácora · 2026-12-12

En la rama `develop/bitacora-integrada` se habilitan las operaciones RPC existentes y se verifica mediante API el alcance, revocación y rechazo de revisión obsoleta. Pasaron 24 pruebas SQLite (seis omitidas sin configuración) y diez pruebas de dominio y restauración con MariaDB 11.4 aislada. La regresión Playwright comprobó la revisión manual de respuestas inciertas y WebView2 registró una observación con API sintética. En el candidato combinado pasaron 45 pruebas de backend con MariaDB aislada. Quedan CI y homologación comercial.
## Adjuntos privados · candidato local · 2026-12-12

Las rutas autenticadas y el cliente permiten listar, cargar y descargar documentos de obra y comprobantes de gasto, con revisión, alcance y verificación SHA-256. Se aprobaron 34 pruebas backend con MariaDB aislada, la regresión Playwright, ESLint y siete pruebas Rust de rutas. La compilación nativa staging pasó y WebView2 cargó bytes sintéticos contra una API simulada; la homologación comercial permanece pendiente; no se modificó producción. Ver contrato en `API-CONTRACT.md`.

# PROGRESS.md — Estado de avance SEFEL 2.0

## Auditoría independiente de B · 2026-12-03

Sobre `82056dc`, B cotejó los requisitos 28 y 71 con el flujo y los casos ejecutados. Las pruebas de gasto real y recuperación privada acreditan partes del requisito. La aprobación de gastos de Terreno y el restablecimiento de contraseña por código temporal siguen pendientes. Corrección de trazabilidad en `docs/backend-audit-traceability`; criterios de aceptación para el siguiente tramo en `backend/docs/AUDITORIA-ALCANCE-B.md`. La implementación de ampliaciones espera el cierre de la consolidación.

## B-008 · Auditoría independiente de respaldos · 2026-12-03

Base `6244675`; rama `develop/backend-backup-completeness`. El ensayo MariaDB 11.4.13 falló en el comportamiento previo y aprobó con `3f99ae8`. La tabla obligatoria ausente ya no produce un snapshot ni un SHA-256. Tras restaurar la tabla en el mismo esquema de prueba, el respaldo vuelve a generarse y su hash coincide. El cambio es distinto de la cobertura de carga y restauración en el PR #36. Sus ramas permanecen bajo la coordinación de A.
## B-009 · Inventario administrativo de sesiones · 2026-12-03

B revisó la rama `develop/backend-session-inventory`. La API rechazaba correctamente una sesión tras un cambio de identidad persistido fuera del proceso, pero el listado y la métrica podían seguir incluyéndola. La corrección `adb11b1` usa la misma verificación de cuenta y versión de identidad para el listado y el conteo. El caso de regresión falla en la base y pasa en SQLite y MariaDB 11.4.13 aislada con la corrección. La forma de respuesta se conserva.

## B-046 · Memoria al restaurar adjuntos · 2026-12-04

B reprodujo el pico en `2bf07c2`: la restauración retenía todos los BLOB de origen y destino de una tabla durante la verificación. `d2b041c`, rama `develop/backend-streaming-restore`, importa y verifica las filas de forma incremental con las mismas huellas canónicas y recuentos. En MariaDB 11.4.13 aislada, un SQLite sintético de 46.317.568 bytes con cuatro comprobantes y un documento pasó de 74.321.926 a 2.611.818 bytes de pico de asignaciones Python según `tracemalloc`. Los cinco archivos se recuperaron byte por byte y coincidió la huella de los 144 bloques. Pasaron 34 pruebas de migración, MariaDB, adjuntos, revisiones y precios. La revisión en GitHub y la homologación de A siguen pendientes.

## B-021 · Respaldo consistente e incremental de MariaDB · 2026-12-04

- **Rama** `develop/backend-streaming-backup`, base `820a365`, cambio backend `cbc05a6`. Requisitos 72, 83, 87 y 91.
- **Causa** El respaldo leía encabezados y partidas en consultas independientes. Una transacción externa confirmada entre ambas lecturas dejó un borrador incoherente en la copia.
- **Corrección** `maria_store.py` copia las filas desde una única transacción de solo lectura. `server_backup.py` calcula la huella por bloques. La regresión en `test_backup_completeness.py` restaura el respaldo en otra base MariaDB y comprueba que el encabezado y la cantidad corresponden al mismo instante.
- **Evidencia local** MariaDB 11.4.13, 158 pruebas aprobadas y respaldo de 63.225.856 bytes con huella verificada. El pico de memoria de Python medido con `tracemalloc` pasó de 69.242.760 a 18.911.988 bytes. La prueba usa datos sintéticos y una escritura confirmada en otra conexión.
- **Siguiente paso** Revisar los controles de GitHub y el [PR #67](https://github.com/bastiiiuuu/SEFEL/pull/67) con A. El ensayo acredita el exportador local y la restauración de la copia de prueba.

> Actualizado después de cada fase/tarea significativa.

---

## Último commit estable
- **Hash**: (pendiente - primer commit)
- **Rama**: `develop/sefel-2.0`
- **Fecha**: 2026-11-27

---

## B-039 · Cobertura del esquema en respaldos lógicos · 2026-12-04

En `2bf07c2` se reprodujo un respaldo lógico con SHA-256 que omitía una tabla de una revisión más reciente del esquema 6. El commit `f2051e0` compara las tablas visibles en MariaDB con las que soporta el formato SQLite. Si falta una tabla obligatoria o aparece una tabla que el formato no contempla, el exportador cancela el intento. Se conserva la copia válida anterior. El ensayo con la migración 007 del PR #61 verificó que se rechaza el respaldo con una oferta registrada y que la oferta queda en origen.

## B-047 · Una restauración por destino MariaDB · 2026-12-04

En `2bf07c2`, dos conexiones podían superar la comprobación de destino vacío y la segunda terminar la importación mientras la primera esperaba antes de crear tablas. El ensayo aislado lo reprodujo con una restauración y con una provisión como primera operación. `5e9570c`, rama `develop/backend-restore-destination-lock`, mantiene un bloqueo nombrado de MariaDB por destino. La otra operación se rechaza antes de copiar el SQLite o crear estructuras. La primera conserva su informe y datos. Una vez liberado el bloqueo, un reintento sobre el destino importado vuelve a recibir el rechazo habitual por esquema ocupado. Queda pendiente la revisión del PR y la homologación de A.

## B-022 · Comprobación del volcado nativo MariaDB · 2026-12-04

B trabaja en `develop/backend-native-restore-check` desde `820a365`. La herramienta de solo lectura `backend/tools/check_native_restore.py` verificó un volcado sintético de MariaDB 11.4.13 restaurado en una instancia nueva. Se cotejaron las huellas de 25 tablas y se observaron 10 disparadores. La herramienta devolvió 1 con el definidor ausente y 0 al restaurar la cuenta bloqueada con los permisos directos previstos. El rechazo del cambio al presupuesto emitido se comprobó por separado. Se conservaron el total de 49,00 de ensayo y los bytes del PDF. Cambio `3997dd3`. Queda pendiente la homologación del candidato integrado por A.

## Fases completadas

| Fase | Estado | Commit | Archivos modificados | Pruebas | Observaciones |
|------|--------|--------|---------------------|---------|---------------|
| 0 - Auditoría RC5 | ✅ Completa | — | Documentación | 124/124 ✅ | Verificación ZIP, GitHub, tests, matriz trazabilidad |
| 1 - Backend/API | ✅ Completa | — | API-CONTRACT.md, DATABASE-SCHEMA.md, types/api.ts, DECISIONS.md | — | Contrato API, esquema BD, tipos TS, 16 ADRs documentados |
| 2 - Arquitectura Tauri | ✅ Completa | — | package.json, tauri.conf.json, tailwind.config.js, index.css, main.tsx, App.tsx | 6/6 ✅ | Proyecto Vite + Tauri inicializado, dependencias alineadas, build y typecheck limpios |
| 3 - Design System Glass | ✅ Completa | — | tokens.ts, index.css (tokens SEFEL Glass), GlassCard, GlassSelect, SearchInput, GlassChart | 6/6 ✅ | Rediseño Glass Premium, paleta oscura profunda #090B12, superficies translúcidas, Apache ECharts |
| 4 - Nav/Login/Dashboard | ✅ Completa | — | Layout.tsx, LoginPage.tsx, DashboardPage.tsx, hooks/AuthProvider.tsx, hooks/useAuth.ts | 6/6 ✅ | Login con RUT/Usuario, fondo arquitectónico, layout con títulos dinámicos y perfil, dashboard con 6 ECharts |
| 5 - Recursos/Partidas/APU | ✅ Completa | — | ResourcesPage.tsx, ItemsPage.tsx, APUPage.tsx | — | Tablas y búsqueda con SearchInput, selectores Radix, desglose donut en APU, costo unitario en vivo |
| 6 - Presupuestos/PDF | ✅ Completa | — | BudgetsPage.tsx | — | KPI ribbon, distinción borrador vs emitido, cálculo Decimal.js, descarga de PDF canónico |
| 7 - Proyectos/Reportes | ✅ Completa | — | ProjectsPage.tsx, ReportsPage.tsx | — | Matriz financiera, compromisos, alertas de saldo negativo, 5 reportes con visualización ECharts y CSV |
| 8 - Admin/Permisos | ✅ Completa | — | AdminPage.tsx, SettingsPage.tsx | — | Administración con RUT chileno (módulo 11), auditoría de seguridad, preferencias visuales funcionales |
| 9 - Integración real | ✅ Completa | — | services/api.ts, hooks/useQueries.ts, páginas CRUD | 6/6 ✅ | 8 pantallas conectadas a endpoints RPC reales, formato wire ($decimal, $bytes), permisos RC5 |
| 10 - Conectividad HTTPS | ✅ Completa | — | services/api.ts, tauri-plugin-http, Cargo.toml | 6/6 ✅ | Transporte nativo HTTP Tauri, TLS estricto contra VPS sefel.example.invalid, evasión total de CORS |
| 11 - Regresión/Perf | ✅ Completa | — | typecheck, eslint, vitest | 6/6 ✅ | 0 errores tsc, 0 advertencias ESLint (--max-warnings 0), 6/6 tests pasando |
| 12 - Build/Distribución | ✅ Completa | — | src-tauri, SEFEL.exe, SEFEL_Setup.exe, SEFEL-Portable.zip | — | Binario Release x64, instalador NSIS y portable zip generados y validados en carpeta limpia |
| 13 - Auditoría/Codex | ⏳ Listo para Codex | — | HANDOFF-CODEX.md, KNOWN-ISSUES.md, DESIGN-SYSTEM.md | — | Handoff completo preparado para auditoría independiente |

---

## B-023 · Sesiones al restaurar MariaDB · 2026-12-04

Rama `develop/backend-recovery-session-revocation`, base `820a365`, herramienta `4aa1bef`. En FastAPI sobre MariaDB 11.4.13, Propietario y Terreno podían usar sus sesiones antes del respaldo. Se restauró la copia en una instancia distinta y la revocación fuera de línea invalidó ambas sesiones. El arranque posterior devolvió `401` para los tokens anteriores y para un código de recuperación ya consumido, y `200` para un ingreso nuevo con TOTP. Se conservaron los controles del archivo de estado y la política de 600 segundos del ensayo. Queda pendiente la aceptación del candidato integrado.

## Tareas completadas (Integración real y flujos funcionales)

- [x] Corregir JSX de Layout, APU, Budgets, Admin, Projects, Reports y Settings
- [x] Corregir types/api.ts (autorreferencia circular WireValue y matriz de permisos RC5)
- [x] Corregir duplicación de métodos en services/api.ts y mapeo completo RPC wire format
- [x] Soporte dinámico de URL del backend en api.ts y pantalla de login (localStorage + healthcheck)
- [x] Implementar capa reactiva TanStack Query v5 (`desktop/src/hooks/useQueries.ts`) para todas las entidades
- [x] Conexión real de todas las pantallas con eliminación de datos simulados mock:
  - **LoginPage**: Autenticación real contra `/v1/login`, resolución de rol (`Administrador`, `Cargo Mayor`, `Jefe de Terreno`), comprobador de conexión al servidor y configuración de URL de API.
  - **DashboardPage**: Cálculo de KPIs reales en tiempo de ejecución con `Decimal` desde presupuestos y proyectos.
  - **ResourcesPage**: CRUD completo de recursos (código, nombre, unidad, costo unitario en CLP, categoría, proveedor vinculado).
  - **ItemsPage**: CRUD de partidas, drawer de detalle con APUs vinculados (`useItemAPUs`), costo unitario calculado y vinculación/desvinculación (`link_apu`, `unlink_apu`).
  - **APUPage**: CRUD de análisis de precios unitarios, desglose de componentes (recursos), costo calculado en vivo (`useAPUTemplateCost`), adición y remoción de componentes.
  - **BudgetsPage**: Creación de presupuestos (`save_budget`), detalle con líneas (`lines`), adición/eliminación de líneas, cálculo total con precisión monetaria (`total`), emisión oficial con inmutabilidad (`issue`), descarga de PDF criptográfico (`document_bytes` en Base64/Uint8Array) y paso a proyecto (`mark_sent`).
  - **ProjectsPage**: Listado de proyectos reales (`projects`), avance de estados (`advance_project`), matriz de control de costos (`cost_summary`), asignaciones internas (`set_allocations`), gastos (`add_expense`, `void_expense`) y compromisos (`add_commitment`, `close_commitment`).
  - **ReportsPage**: 5 reportes reales con tabla en vivo y exportación CSV (`\uFEFF` UTF-8 BOM): Catálogo de Recursos, Catálogo de Partidas, Desglose de APU, Presupuesto Detallado y Resumen de Presupuestos.
  - **AdminPage**: Gestión de cuentas de usuario (`accounts`, `create_account`, bloqueo/desbloqueo de 8h), tabla de eventos de auditoría de seguridad (`security_events`) y gestión de IPs bloqueadas (`ip_blocks`, `block_ip`, `unblock_ip`).
  - **SettingsPage**: Edición de datos de empresa (`company`, `save_company`), descarga de respaldo binario SQLite (`backup`), carga de datos de demostración (`load_demo`), selector de tema (Light/Dark/Sistema) y diagnóstico de conexión.
- [x] Creación de `desktop/start_backend.py` con FastAPI local sobre SQLite, usuarios estándar (`admin`, `cargomayor`, `jefeterreno`) y datos demo poblados.
- [x] Validaciones de código y compilación 100% limpias:
  - `npm run typecheck` → Exit 0 (0 errores)
  - `npm run lint` → Exit 0 (0 errores, 0 warnings con `--max-warnings 0`)
  - `npm test` → Exit 0 (6/6 tests passing)
  - `npm run build` → Exit 0 (`dist/` generado exitosamente)
- [x] Verificación de permisos y reglas de menor privilegio RC5 contra backend:
  - `admin` (Administrador): Acceso exclusivo a auditoría y seguridad. Intentos de invocar operaciones de negocio (`resources`) son rechazados con HTTP 403.
  - `cargomayor` (Cargo Mayor): Acceso completo a negocio, catálogo, presupuestos, proyectos, respaldos y configuración.
  - `jefeterreno` (Jefe de Terreno): Acceso operativo a proyectos y gastos de terreno.

---

## B-030 · Verificación de disparadores de revisión · 2026-12-04

Base `2bf07c2`, corrección `72ba477`. Un volcado nativo de MariaDB 11.4.13 con los disparadores del SQL 006 produjo dos falsos positivos. La corrección reconoce la señal incondicional equivalente y verificó los catorce disparadores del volcado. La regresión conserva el rechazo de definidores sin permisos, disparadores omitidos y cuerpos alterados. En el ensayo combinado se conservaron los dos PDF, sus importes, la bitácora, los adjuntos y el alcance de Terreno.

## B-024 · Último respaldo disponible en el monitor · 2026-12-04

Rama `develop/backend-backup-monitoring`, base `820a365`, cambio `ca079ce`. Con FastAPI conectado a MariaDB 11.4.13 aislada, la versión previa mostraba como disponible un SQLite de cero bytes sin huella. El cambio seleccionó el respaldo programado de 208.896 bytes, cuya huella se cotejó por separado. Al retirar la huella, la API pasó a `unavailable`. Se conservaron el endpoint, sus campos y sus permisos. Queda pendiente la homologación del panel con el candidato integrado.

## Instrucciones para ejecutar la aplicación

### 1. Iniciar el servidor Backend Python
```powershell
cd C:\Users\basti\Downloads\SEFEL-2.0\desktop
python start_backend.py
```
El servidor arrancará en `http://127.0.0.1:8766/v1` con base de datos SQLite local pre-poblada.

### 2. Iniciar el Frontend Desktop
```powershell
cd C:\Users\basti\Downloads\SEFEL-2.0\desktop
npm run dev
# o para probar el build de producción:
npm run preview
```
La aplicación abrirá en `http://localhost:5173` (dev) o `http://localhost:4173` (preview).

### Acceso al entorno de ensayo

Solicitar cuentas temporales al responsable del servidor por un canal privado.

## B-048 · Validación previa a la provisión de MariaDB · 2026-12-04

En el [hallazgo #96](https://github.com/bastiiiuuu/SEFEL/issues/96), `provision` creaba el esquema antes de examinar el origen. Se reprodujo en MariaDB 11.4.13 aislada, con un archivo SQLite ausente, inválido y con un esquema distinto. `ead7356`, rama `develop/backend-provision-preflight`, valida y respalda el origen antes de crear el destino, dentro de la misma lectura SQLite. La regresión reintenta con un SQLite válido y el mismo nombre, verifica el informe y lee la empresa importada. Pendiente la revisión y homologación de A.

## B-025 · Costos unitarios exactos en MariaDB · 2026-12-04

Rama `develop/backend-exact-maria-unit-price`, base `820a365`, cambio `cd1c605`. La restricción anterior rechazó con 1264 una partida que el dominio podía calcular con las escalas admitidas. En MariaDB 11.4.13 aislada, la migración 012 se aplicó dos veces. Una prueba conservó un costo compuesto de 16 decimales y restauró el PDF nuevo y el histórico con bytes idénticos. Falta homologar la migración con el candidato integrado.

## B-033 · Integridad del PDF al registrar el envío · 2026-12-04

En `2bf07c2`, el registro de envío de una revisión comprobaba que existiera una fila del PDF, aunque la descarga rechazara sus bytes por una huella incorrecta. La regresión falló en SQLite antes de corregir el backend. El commit `4383de9` reutiliza la verificación SHA-256 dentro de la transacción que crea el proyecto. La prueba pasó en SQLite y MariaDB 11.4 aislada. Verifica el rechazo por ausencia o huella incorrecta, la ausencia de proyecto y evento en ambos casos y la creación de ambos con el PDF válido. Quedan los controles de GitHub y la revisión de A.

## Estado del Binario Nativo Tauri y Pendientes para Codex

1. **Bloqueo de compilación del ejecutable Tauri (`SEFEL.exe`)**:
   - Limitación del entorno: La máquina Windows no tiene instalado el compilador/enlazador de C++ (`link.exe` y las librerías del Windows SDK como `kernel32.lib` para el toolchain MSVC, ni `as.exe` para GNU).
   - Solución requerida en el host para generar el instalador final `.exe`/`.msi`:
     ```powershell
     winget install Microsoft.VisualStudio.2022.BuildTools --override "--add Microsoft.VisualStudio.Workload.VCTools --includeRecommended"
     ```
     Una vez instalado, ejecutar `npm run tauri:build` desde `desktop`.
2. **Pendiente para la auditoría de Codex**:
   - Ampliación de la suite de pruebas unitarias y de integración end-to-end con mocks de red avanzados.
   - Auditoría de seguridad del almacenamiento de tokens en `localStorage` vs IPC seguro de Tauri.
   - Pruebas de estrés y concurrencia sobre SQLite con múltiples clientes simultáneos.

---

## B-036 · Publicación de respaldos y auditoría de éxito · 2026-12-04

En `2bf07c2`, el evento de éxito se confirmaba antes de verificar el SQLite y escribir su SHA-256. Un fallo de lectura dejaba un evento adicional y una ruta de huella ocupada se sobrescribía. Las dos regresiones se reprodujeron en MariaDB aislada. El commit `f820af3` reserva la huella con creación exclusiva, limpia los archivos del intento incompleto y registra el evento después de publicar el par verificado. El archivo verificado sigue disponible cuando falla la escritura del evento. Quedan los controles de GitHub y la revisión de A junto con el monitor del PR #70.

## B-026 · Archivos protegidos durante la migración · 2026-12-04

Rama `develop/backend-migration-artifact-safety`, base `af91220`, cambio `8593730`. En MariaDB 11.4.13, se reprodujo con un origen sintético la sustitución del SQLite por el informe. Con la corrección, la CLI rechazó la ruta ocupada, el origen conservó su huella y el destino siguió vacío. La CLI completó la importación con un archivo nuevo y verificó 24 tablas de dominio. La regresión confirmó dos copias previas distintas en el mismo segundo y la protección de los archivos de provisión. Falta homologar el candidato integrado.

## B-035 · Diagnóstico por fila en archivos CSV · 2026-12-04

En `2bf07c2`, una comilla sin cerrar después de un encabezado válido abortaba la vista previa con un error general. El commit `357af1e` incluye en el informe la primera línea física del registro inválido. La lectura se detiene allí porque los saltos de línea posteriores pueden pertenecer al mismo campo. La confirmación devuelve cero registros creados, incluso cuando había filas válidas antes del error. Las pruebas de Recursos, Partidas y APU cubren el caso en SQLite y MariaDB aislada. Quedan los controles de GitHub y la revisión de A.

## Archivos creados (Fase 0-1)
- `AGENTS.md` — Instrucciones obligatorias del proyecto
- `PROGRESS.md` — Este archivo
- `REQUIREMENTS-MATRIX.md` — Matriz de trazabilidad (14 módulos, 100+ funcionalidades)
- `API-CONTRACT.md` — Contrato API v1 completo (endpoints, wire format, schemas)
- `DATABASE-SCHEMA.md` — Esquema MariaDB v6 (22 tablas, triggers, checks, índices)
- `DECISIONS.md` — 16 ADRs documentados (ADR-001 a ADR-016)
- `desktop/src/types/api.ts` — Tipos TypeScript completos (427 líneas)

---

## B-049 · Inventario de la reversión histórica · 2026-12-04

En MariaDB 11.4.13 aislada, `2bf07c2` marcó el esquema como 5 aunque después del informe de actualización se había creado una tabla con datos. `76b7aee`, rama `develop/backend-rollback-table-inventory`, rechaza la reversión si el inventario actual difiere del informe. La regresión conserva la reversión válida, el rechazo de cambios en filas, el esquema 6 y la fila ajena al informe. Pendiente la revisión de A.

## B-027 · Verificación de emitidos antes de migrar · 2026-12-04

Rama `develop/backend-restore-issued-integrity`, base `af91220`, código `5f95822`. En MariaDB 11.4.13, el importador anterior marcó como coincidente la tabla que contenía un PDF con huella inválida. La API del destino rechazó el documento. Con el nuevo control, la CLI devuelve el diagnóstico antes de crear tablas y el origen conserva sus bytes. También se probaron subtotales ausentes o inválidos y una restauración limpia que conservó importes, PDF y emitidos pendientes de PDF. Pendiente de revisión e integración por A.

## B-031 · Celdas decimales de Excel · 2026-12-04

Rama `develop/backend-excel-decimal-import`, base `2bf07c2`, cambio `7629dfe`. La vista previa rechazaba las celdas numéricas válidas con consumo o factor `0,000001`. La conversión recupera el decimal antes de aplicar la validación de escala. Las pruebas de importación comprueban el costo exacto en SQLite y MariaDB, el rechazo de un séptimo decimal y la atomicidad al confirmar. Pendiente de integración por A.

## Comandos ejecutados (esta sesión)
```bash
# Verificación entorno
node --version      # v24.19.0
npm --version       # 11.17.0
python --version    # 3.13.14
rustc --version     # 1.100.0
cargo --version     # 1.100.0

# GitHub comparison
git ls-remote https://github.com/bastiiiuuu/sefel-desktop
# → HEAD at v1.8.0-rc4-prototipo (RC4), local is RC5

# Estructura proyecto
mkdir -p SEFEL-2.0/{desktop/src/{app,components,features,layouts,pages,services,hooks,stores,types,theme,utils},desktop/src-tauri,docs,tests,scripts,backend}

# Dependencias Python
cd SEFEL-Redisenado-RC5/Codigo; python -m pip install -r requirements-dev.txt

# Tests regresión (124 tests)
cd SEFEL-Redisenado-RC5/Codigo; python -m unittest discover -s . -v
# Ran 124 tests in 31.284s — OK (skipped=1)
```

---

## B-040 · Restricciones vigentes en la restauración lógica · 2026-12-04

En `2bf07c2`, una copia SQLite con un índice local de correo único trasladó esa restricción a MariaDB y rechazó el alta de un segundo contacto con el mismo correo. El commit `f677499` genera las tablas e índices desde el esquema vigente, valida las tablas y las referencias del origen y comprueba el orden de importación antes del DDL. El ensayo preservó las filas y bytes del origen y permitió la segunda alta después de restaurar. Pendiente de controles de GitHub e integración.

## Errores encontrados (esta sesión)
- Ninguno en tests de regresión (124/124 OK)
- Encoding issue en REQUIREMENTS-MATRIX.md (caracteres acentuados) — menor, no afecta funcionalidad

---

## Próxima tarea concreta
**Iniciar Fase 2 - Arquitectura Tauri:**
1. `cd desktop && npm create vite@latest . -- --template react-ts`
2. `cd desktop && npm install`
3. `cd desktop && npm install -D tailwindcss postcss autoprefixer && npx tailwindcss init -p`
4. `cd desktop && npm install @tauri-apps/cli @tauri-apps/api`
5. `cd desktop && npx tauri init`
6. Configurar dependencies: TanStack Query, React Router, React Hook Form, Zod, Lucide, Radix UI, ECharts, Motion, decimal.js, file-saver
8. Configurar ESLint + Prettier + TypeScript strict
9. Configurar Vitest + RTL + Playwright

---

## Fase Final — Compilación, Resolución WebView2Loader y Entrega

### 1. Resolución de Dependencias del Ejecutable
- En compilaciones bajo MinGW-w64 (`x86_64-pc-windows-gnu`), `webview2-com-sys` enlaza dinámicamente con `WebView2Loader.dll` (la versión estática `WebView2LoaderStatic.lib` requiere el runtime MSVC, inexistente en el entorno).
- Todas las demás dependencias (`kernel32.dll`, `user32.dll`, `msvcrt.dll`, `advapi32.dll`, etc.) son nativas del sistema operativo Windows.

### 2. Entregables Finales y Hashes Criptográficos (SHA-256)

Ubicados en la raíz del proyecto local `C:\Users\basti\Downloads\SEFEL-2.0\`:

| Entregable | Tamaño | SHA-256 |
|------------|--------|---------|
| **`SEFEL.exe`** | ~28.8 MB | `44C83B6507C08AAFB8F45B2D5EDDA9F4C978C8BB4D08C005BDD556EC8CD2B78A` |
| **`SEFEL_Setup.exe`** | ~5.93 MB | `859A65557964D6929E161FB4DBAF470651C00AB80101C6AB05A0568B1D94DD43` |
| **`SEFEL-Portable.zip`** | ~6.87 MB | `C2157DA0DB284B3FE73D37CE8B45B740FC7D6E1173A9FD038621B055A58C391D` |
| **`WebView2Loader.dll`** | ~160 KB | `86545B66CDB0603BC26B626FB9AD610CB6E71F28D468F5EA66DF23B03DDA96D5` |

### 3. Fase 14 — SEFEL Executive Glass & Cumplimiento Integral de Alcance Académico
- **Eliminación Total de Popups de Navegador:**
  - 0 llamadas a `window.confirm` o `window.alert`. Reemplazados por el modal nativo `GlassDialog` y el sistema de alertas no invasivas `useToast` (`GlassToast`).
- **Autogeneración de Códigos Institucionales:**
  - Los formularios de Presupuestos, Partidas, Insumos, APU y Contactos generan automáticamente códigos secuenciales (`PRE-000001`, `PAR-000001`, `REC-000001`, etc.) al dejarse en blanco.
- **Edición In-Situ de Cubicaciones:**
  - Las líneas de presupuestos en borrador cuentan con edición directa de cubicación/cantidad sin requerir eliminar y recrear la partida.
- **Rediseño del Dashboard Ejecutivo:**
  - Reemplazo de tarjetas con jerga técnica de infraestructura (`MariaDB Operativo 100%`) por métricas ejecutivas de negocio (`Cartera Cotizada Total`).
  - Eliminación de fechas duplicadas en la gráfica temporal `Evolución y Flujo Acumulado` mediante agregación cronológica en formato chileno `DD/MM`.
  - Reorganización a cuadrícula 2x2 espaciosa con resúmenes centrales en los gráficos de dona y leyendas laterales.
- **Esquema MariaDB Limpio:**
  - Archivo `database/schema_v6_clean.sql` con 108 sentencias DDL (tablas, constraints, llaves foráneas y triggers de inmutabilidad) sin datos de demostración.
- **Calidad de Código y Verificación:**
  - `npm run typecheck` → Exit code 0 (0 errores).
  - `npm run lint` → Exit code 0 (0 errores, 0 warnings con `--max-warnings 0`).
  - `npm test` → Exit code 0 (6 de 6 pruebas unitarias aprobadas).
  - `npm run build` → Exit code 0 (`dist/` generado en 2.06s).
  - Ejecutable probado en carpeta limpia con respuesta de proceso activa (`Responding: True`).

## Preparación para revisión de código — 2026-11-27
- Se preparan commits separados de interfaz, funcionalidad, esquema SQL, distribución y documentación en `develop/sefel-2.0`.
- Verificación ejecutada: `npm run typecheck`, `npm test` (6/6) y `npm run build` aprobados. El build advierte de un bundle JavaScript de 1.851,37 kB.
- `npm run lint` falla con 7 errores en 5 archivos; `npm run format:check` falla por la configuración `tailwindConfig` de Prettier. Pendientes descritos en KNOWN-ISSUES.md.
- No se ejecutaron E2E, pruebas del EXE ni importación del esquema SQL durante esta preparación. Los binarios existentes conservan los SHA-256 registrados arriba; no se recompilaron con Tauri.
- `SEFEL_backup_v2.exe` se mantiene como respaldo local sin incluir. No se realiza push en esta tarea.

## Correcciones de auditoría — 2026-11-27

Se corrigieron token en memoria, limpieza de sesión/caché, perfil confirmado por servidor, presentación monetaria exacta con dos decimales, exportación condicionada a consultas exitosas, mensaje de descarga y configuración de producción controlada por despliegue. Se retiraron del índice las bases locales y se eliminaron las tablas de credenciales de la documentación. La revisión de credenciales vigentes y del historial Git corresponde al responsable del servidor.

Pendientes: H03 backend RC5 y pruebas de emisión/restauración; H04 acuerdo de cliente opcional; H06 acuerdo de consulta para Terreno; H09 concurrencia con formularios abiertos; H11 compilación y firma nativa; H12 cobertura E2E nativa. Los binarios publicados pertenecen a la entrega anterior.

El usuario delegó la decisión sobre H04/H06. Se permite cliente vacío al guardar borradores y se habilita consulta de Recursos, Partidas y APU a business. Las mutaciones requieren catalog en formularios y acciones. La emisión y validación efectiva del servidor deben comprobarse en RC5.

### Verificación de las correcciones

- Typecheck y compilación web aprobados.
- ESLint termina con código 0. La dependencia jsx-ast-utils imprime dos avisos de resolución de import.meta sin errores de reglas.
- Vitest aprueba 12 pruebas en 5 archivos, incluidas expiración, limpieza de caché, rol no confirmado y precisión monetaria.
- Prettier aprueba después de corregir tailwindConfig y aplicar el formato configurado a los 50 archivos fuente afectados.
- test:regression ejecuta el build en Chrome con red interceptada y datos ficticios. Se comprobaron borrador sin cliente, sesión vencida, consulta de APU de Terreno y centavos en pantalla/CSV, además de cuatro tamaños/escalas del login.
- El test de navegador requiere Chrome instalado y representa el frontend compilado con API simulada. La suite E2E histórica y el ejecutable Tauri requieren trabajo posterior.
- La autorización del usuario delegó los criterios H04/H06. La validación real del servidor, rotación de credenciales, historial Git, firma y actualización de binarios siguen pendientes.


## 2026-11-28 — Reglamento colaborativo
- Incorporado íntegramente en AGENTS.md el reglamento aportado por el usuario (17 secciones), conservando las instrucciones existentes.
- Armonizadas las reglas de ramas y preparación de base limpia con el reglamento. Sin cambios de aplicación, infraestructura ni credenciales.
- Verificado que el texto completo aportado está incluido. Publicación Git pendiente.

## H09 y fuente backend — 2026-11-28

Se incorporó backend/ desde el ZIP RC5 entregado por B. Los 52 archivos originales conservan sus huellas. Se añadieron cuatro ejecuciones de prueba del contrato de concurrencia, dos con SQLite y dos con MariaDB, usando dos instancias API y dos sesiones por escenario.

Verificación de esta rama: 94 pruebas aprobadas sin omisiones en una instancia MariaDB 11.4.13 local desechable. Además se repitieron el caso económico de 55.000, el cambio de maestro a 27.000 por unidad y la restauración en otra MariaDB con PDF idéntico. La instancia se detuvo al finalizar.

El servidor ya rechaza la revisión original obsoleta. El cliente debe conservar esa revisión por formulario en lugar de sustituirla por lecturas ajenas. La dependencia con A y la aceptación conjunta se documentan en backend/docs/H09-CONCURRENCIA.md. H09 permanece abierto hasta integrar y verificar ese ajuste. Se solicitó autorización para el ajuste puntual de desktop/src, conforme al reglamento colaborativo.

El usuario confirmó «Solo PR backend para A». Esta entrega se limita a incorporar RC5, verificar el contrato y preparar la integración de H09. El ajuste de desktop/src queda a cargo de A.

## Consolidación inicial — 2026-11-29

La rama funcional de frontend se combinó con Atelier local y el backend integrado en main. El anfitrión comercial anterior se reemplazó con sefel.example.invalid. Staging conserva loopback. Inicio de sesión consulta Bloq Mayús y Bloq Num desde Windows al recuperar el foco y desde eventos locales del teclado.

Siguiente alcance local: registro RUT con aprobación, unicidad y cambios de esquema probados de extremo a extremo. El esquema 6 importado aún no incorpora esa identidad. No publicar una compilación staging como entrega comercial. Procedimiento histórico pendiente de coordinación, rotación y destino remoto nuevo.

## B-045 · Reintentos al registrar un envío · 2026-12-04

En `2bf07c2`, repetir el envío del mismo presupuesto con la revisión vigente devolvía el mensaje de registro duplicado, aunque el proyecto ya existía. El commit `b762028` confirma el registro existente y conserva el proyecto, su estado y la revisión global. Se mantiene el rechazo por `If-Match` obsoleto y por un proyecto asociado a otro documento de la familia. Pendiente de controles de GitHub e integración.

## Registro autorizado y propietario

Implementados en la copia limpia. Ver backend/docs/IDENTIDAD-TRABAJADORES.md para la extensión de esquema, permisos, inicialización, recuperación y el perfil de staging.

## B-041 · Comprobación de adjuntos antes de restaurar · 2026-12-04

En `2bf07c2` se aceptaban copias con adjuntos cuyos bytes, tamaño o numeración de fragmentos no coincidían con el registro. El commit `23b95c5` comprueba los dos tipos de adjuntos antes de crear la copia previa y las tablas de destino. Recupera el método de verificación incremental del PR #66 como función compartida. Los tres casos inválidos se rechazan en MariaDB aislada y la copia íntegra conserva los bytes de ambos adjuntos. Pendiente de integración.

## B-050 · Protección del informe de actualización histórica · 2026-12-04

En MariaDB 11.4.13 aislada, `2bf07c2` sobrescribió el archivo sintético de configuración al usar la misma ruta como `--config` y `--report`. `b4a49e9`, rama `develop/backend-upgrade-report-safety`, rechaza la colisión antes de copiar el respaldo previo o cambiar el esquema. Las pruebas también verifican que una escritura fallida conserve el informe anterior y que pueda renovarse al repetir la actualización después de una reversión válida. Pendiente revisión de A.

## B-028 · Gestión de bloqueos según el rol · 2026-12-04

Rama `develop/backend-account-lock-hierarchy`, base `af91220`, cambio `a54cb60`. FastAPI con SQLite y MariaDB 11.4.13 valida que el perfil técnico conserve la gestión de bloqueos de trabajadores y que el propietario gestione los de perfiles administrativos. En los dos entornos se comprobó que un rechazo conserva el bloqueo existente y que la operación autorizada permite volver a iniciar sesión. Queda pendiente la integración por A.

## Línea base de consolidación · 2026-11-30

Base local 131d11d y API central RC5 confirmada por HTTPS. La auditoría del catálogo identificó 27 recursos y 10 partidas con sus APU. La corrección está preparada y su aplicación en producción sigue pendiente de evidencia.

## Registro abierto · 2026-11-30

El cliente omite la invitación y muestra la solicitud pendiente. La API acepta solicitudes abiertas sin cambiar el esquema. Una solicitud duplicada conserva las credenciales originales y el RUT no permite iniciar sesión hasta la aprobación. La prueba local de este flujo pasó. Pendiente de homologación y despliegue.

## B-029 · Restablecimiento temporal de contraseña · 2026-12-04

Rama `develop/backend-password-reset-domain`, base `af91220`, implementación `066a968`. MariaDB 11.4.13 verificó emisión autorizada, reemplazo, expiración, revocación por cambio de versión, reversión de una escritura fallida y un solo canje concurrente válido. FastAPI rechazó la sesión y la contraseña previas y aceptó la nueva. Un código pendiente quedó fuera de la restauración lógica. El contrato de emisión y canje HTTP queda propuesto a A en `API-CONTRACT.md`.

## Asignaciones de proyectos · 2026-11-30

La API limita a Jefe de Terreno a proyectos asignados, gastos, compromisos y saldos asociados. La revocación se comprueba con la misma sesión mediante pruebas HTTP aisladas en SQLite y MariaDB. La edición, emisión, exportación comercial y los PDF comerciales quedan reservados a perfiles comerciales. Se agregó la migración 002 y se mantienen sin aplicar los cambios en la VPS.

## B-043 · Familias de presupuestos en la restauración lógica · 2026-12-04

En `2bf07c2` se reprodujo la importación de una revisión con raíz incorrecta, otra con padre en borrador y una familia con dos proyectos. El commit `7537396` valida el parentesco y el máximo de un proyecto antes de preparar el destino. Los tres casos se rechazan y una familia íntegra conserva sus vínculos y los bytes del PDF al restaurar en MariaDB aislada. La comprobación puede reutilizarse en el auditor del PR #66.

## Segundo factor administrativo · 2026-11-30

Implementación para la API y acceso de escritorio. Se probó el vector TOTP, el rechazo de sesiones sin segundo factor, los códigos de recuperación de un solo uso y el límite por cuenta. Inscripción mediante consola privada. Pendiente la inscripción en la VPS y la homologación detrás de HTTPS.

## Cierre comercial · 2026-11-30

Se retiraron los controles de invitaciones de Administración. El listado permite buscar por nombre, RUT y correo, filtrar estados y perfiles y confirmar cambios de acceso. La aprobación exige seleccionar un perfil. Se prepara la verificación de la instancia comercial antes de migraciones.

## Administración y temas · 2026-11-30

Solicitudes y trabajadores abre como primera pestaña de Administración. Búsqueda, filtros y tabla comparten el mismo panel. Se ajustaron los tonos de fondo de ambos temas para reducir el rosado.
## Encabezado de cotización

Las cotizaciones nuevas ahora muestran el encabezado, el folio y los datos de empresa y cliente en dos columnas, siguiendo la hoja Presupuesto RESUMEN. Pasaron 14 pruebas de PDF y flujos, incluida la inmutabilidad del documento guardado.

## Integración comercial · 2026-11-30

El diagnóstico 859f1a0 y el escaneo de secretos pasaron por push. Los siete controles del PR #11 pasaron por pull_request sobre 64f85b6. GitHub integró 6a7bc3e en main y se sincronizaron develop/frontend y develop/backend por avance rápido. Se generaron el instalador, el portable y el paquete del servidor con el mismo árbol de código integrado.

## Catálogo y gráficos · 2026-11-30

APU y Reportes comparten colores por categoría. Se retiraron etiquetas superpuestas, se ajustó el contraste de ejes y leyendas y se muestran importes exactos al consultar los gráficos. Recursos conserva el importe en una línea, y Partidas usa encabezados y acciones legibles en ambos temas. Validación automatizada con TypeScript, ESLint y Vitest. La inspección nativa queda pendiente.

## Homologación local del candidato comercial · 2026-11-30

El candidato 64f85b6 coincide con el código cliente y servidor de main en 52e5495. Pasaron 136 pruebas sobre MariaDB 11.4, incluidas migración, rollback protegido e inmutabilidad. El binario empaquetado autenticó y consultó el catálogo en aislamiento. La restauración sintética verificó diez disparadores y el rechazo de una modificación tras reconstruir el definidor bloqueado.

## Tablas de Presupuestos y Administración · 2026-11-30

Corregido el contraste de las tablas en ambos temas, el recorte horizontal de Administración y la separación de importes y cubicaciones en Presupuestos. TypeScript, ESLint y 46 pruebas Vitest aprobados. Pendiente inspección en el cliente nativo.



## Operación colaborativa y primera comprobación local de A · 2026-12-03

Base `1a11d49`. PR #15 y #16 integrados, ningún PR abierto al inicio. Los cuatro workflows observados en main concluyeron correctamente. GitHub muestra la release comercial 131d11d y las prepublicaciones de presentación y homologación. A-001: `npm run test:regression` completó ocho escenarios con API simulada. Se cotejaron identificador comercial `cl.sefel.desktop`, NSIS, origen HTTPS y CSP en la configuración Tauri y el script de distribución. Instalación física, acceso y actualización firmada continúan sin acreditar. El build advierte por tamaño del bundle y una importación dinámica redundante.

Punto de continuación: rama `develop/operacion-colaborativa`, base indicada arriba, ajustes de documentación y tablero. A continúa con entrega y regresión nativa local en A-001 y A-004. B puede iniciar B-001 y B-002 en copia separada. A-002 espera autorización específica para VPS. El commit y el diff final se identifican en el PR de esta rama.

### Validación local posterior · A-001 y A-004

Sobre el mismo árbol de aplicación de `1a11d49` pasaron ESLint y 47 pruebas Vitest. La compilación Tauri staging generó EXE, NSIS y SHA-256 fuera del repositorio. El ejecutable abrió y autenticó contra FastAPI de loopback con SQLite sintética. En WebView2, cambiar el APU conservó la instancia ECharts, y Recursos → Proyectos → Dashboard terminó con una sola ruta activa. La identificación del instalador staging es `cl.sefel.desktop.staging`, separada de `cl.sefel.desktop`. El enlazador GNU emitió una advertencia sobre manifiestos. El SHA-256 del instalador staging probado como artefacto es `D5D105995C8FADB94677E7D6CD6D77E998E5D3E9056F9CB3585A912B5CA6FDF4`. La prueba abrió el EXE portable. Queda por ejecutar el instalador y la actualización en otro Windows.

Los formularios de Recursos, Contactos, Administración, Presupuestos, Partidas, Proyectos y APU usan overlays propios que todavía requieren cotejo de foco y cierre. Seguir con A-004 en esas vistas y usar los resultados de QA para separar fallas de accesibilidad de preferencias visuales. Los datos de producción, la VPS y las Releases quedan fuera de esta ejecución.

El registro privado de una restauración comercial aislada muestra 23 tablas, 10 disparadores, esquema versión 6 y cero PDF con SHA-256 incorrecto. Registró diez definidores faltantes. Un ensayo funcional separado demostró emisión y rechazo de edición y borrado, pero corresponde a otra copia. A-002 requiere reunir restauración, resolución de definidores y pruebas funcionales para una misma copia identificada antes de acreditar su recuperación. Evidencia sanitizada adicional en el PR #23.

## B-004 · Comparador Sodimac con persistencia central MariaDB, API, historial e impacto (Rol B temporal) · 2026-12-03

- **Rama:** `develop/backend-b004` (sincronizada con `origin/main` `e79f6dc`).
- **Cambios realizados:**
  - `backend/src/core.py` y `backend/src/migrate_to_maria.py`: Agregada tabla `price_reference_history` compatible con SQLite y migración a MariaDB (`schema_from_sqlite`), junto con los métodos `record_price_reference`, `price_references` y `evaluate_price_impact`.
  - `backend/src/api_server.py`: Expuestos `price_references`, `evaluate_price_impact` (`business`) y `record_price_reference` (`catalog` + `If-Match`).
  - `backend/src/sodimac_reference.py`: `ControlledSampleSource` (sin red), `normalize_unit_price`, `PriceHistoryStore` y `evaluate_price_impact` sin alterar maestros ni emitidos.
  - `API-CONTRACT.md`: Documentado contrato API de B-004.
  - `backend/src/test_demo_reference.py`: Agregadas pruebas HTTP/RPC y `MariaDemoReferenceTests` para validar persistencia central, normalización, historial e inmutabilidad de emitidos en MariaDB 11.4.
- **Restricción respetada:** Extracción automática externa no autorizada permanece desactivada.

### B-010 · Validación del comparador integrado

La auditoría de B reprodujo respuestas internas y persistencia de una cantidad no finita en datos sintéticos. La corrección `8f61141` valida los decimales de referencia y traduce al error RPC 422 las conversiones fuera de la precisión calculable. Las pruebas de SQLite y MariaDB acreditan que las entradas inválidas no cambian el historial ni la revisión. Se mantiene la normalización a cuatro decimales, sin uso de red.

GitHub confirmó que PR #17 fue integrado en `f3ddaf6`; las siete comprobaciones obligatorias aprobaron el head. Rama A `develop/frontend-continuidad-a`. Los cuatro archivos de trabajo sin commit de B se conservaron en su checkout independiente.

A-001: cotejados el identificador comercial único, la CSP aislada de staging y los hashes publicados en su manifiesto local anterior. Sigue pendiente la instalación comercial en el segundo Windows y validar TOTP y permisos contra backend compatible. A-002 continúa bloqueada por autorización de VPS. A-003: propuesta de contrato de asignaciones e inactividad documentada en `eaa8b3d`; falta confirmar con B.

A-004: `0af00bc` corrige el contraste del catálogo APU en tema claro y usa el diálogo compartido con bloqueo del fondo y retorno de foco en Recursos. TypeScript, ESLint, 47 Vitest y nueve casos Playwright pasaron. Staging Tauri compilado localmente. Prueba WebView2 con fixture de loopback verificó apertura, ciclo de Tab, Escape, restauración de foco y visualización de APU. Evidencia privada en Staging-Frontend-Continuidad-A con manifiesto, capturas y salida nativa. Próxima tarea local: cotejar los diálogos de Presupuestos, Proyectos y Administración con el mismo criterio.

## Auditoría A-002 y coordinación de ramas · 2026-12-03

PR #18 integrado como `da2da2d` después de confirmar siete controles obligatorios para `e4bc046`. Durante el relevo temporal, Antigravity ocupa el rol B bajo las mismas reglas de AGENTS y el mismo contrato API. Los ficheros locales de B no se modificaron.

Con autorización de auditoría de solo lectura, desde la red móvil se observaron HTTP 200 en salud comercial y presentación y TLS 1.2/1.3 con validación de confianza. El certificado servido por Let's Encrypt incluye el SAN esperado y vence el 7 de diciembre de 2026 a las 04:16:40 en Chile. El puerto HTTP 80 no respondió desde la red de prueba. No se alcanzaron los puertos TCP 3307, 8769 y 18767 desde esa red. Estas observaciones no prueban disponibilidad sostenida, renovación automática ni exposición desde otras redes.

SSH 2222 agotó el tiempo de espera tras el cambio de IP móvil. Se preparó un inventario sanitizado de solo lectura para la consola VPS. Quedan pendientes terminación y renovación efectivas, reglas y ACL internas, identidad/grants de MariaDB, configuración FastAPI, respaldo periódico y registros. Se mantuvo la documentación de validación y reversión en PUESTA-EN-MARCHA. No hubo cambios en la VPS.

A-007: GitHub aún marca 131d11d como última versión comercial. Authenticode del instalador local 31e8705 devolvió NotSigned. Quedaron separados checksum, firma del editor y verificación del actualizador en la guía operativa. Siguiente acción local: diseñar y ensayar firma del actualizador en staging con clave de ensayo sin publicar.

## Inventario interno A-002 · 2026-12-03

El inventario autorizado confirmó que Caddy escucha en HTTPS con su interfaz administrativa desactivada. FastAPI y MariaDB escuchan en loopback. Comercial y presentación usan esquemas separados, credenciales no root y configuración TOTP presente. La revisión de ACL no encontró entradas de permiso para los grupos amplios comprobados en los archivos inspeccionados. Los servicios SEFEL observados usan Local Service y disparadores de arranque. En el tramo de 200 líneas inspeccionado no hubo coincidencias de error comercial. Presentación requiere revisar sus errores por separado.

La tarea diaria terminó con código 0. Su código de salida no demuestra que cubra el esquema activo. Se observaron carpetas de respaldo comercial verificado. Falta identificar el destino de la tarea, cotejar alcance real de grants e identidades, comprobar renovación TLS y verificar restauración con disparadores. Sin cambios de configuración en la VPS. Inventario íntegro conservado de forma privada.

El 3 de diciembre ambas rutas de salud volvieron a responder HTTP 200 con verificación TLS. El certificado observado vence a las 07:16:40 UTC del 7 de diciembre. Renovación automática aún sin acreditar.

El registro privado de una restauración comercial aislada muestra 23 tablas, 10 disparadores, esquema versión 6 y cero PDF con SHA-256 incorrecto. Registró diez definidores faltantes. Un ensayo funcional separado demostró emisión y rechazo de edición y borrado, pero corresponde a otra copia. A-002 requiere reunir restauración, resolución de definidores y pruebas funcionales para una misma copia identificada antes de acreditar su recuperación. Evidencia sanitizada adicional en el PR #23.

## Seguimiento de CI de A · 2026-12-03

El PR #20 quedó integrado en e79f6dc. Su último SHA c1d3a27 aprobó las siete comprobaciones, incluidas compilaciones comercial y staging. El lint histórico se corrigió con una importación estática de tipo en 3c3a60e. La variante backend sigue en revisión en PR #29; la comprobación con dos clientes nativos y MariaDB permanece pendiente.

El registro histórico muestra que ambos recorridos se detuvieron antes del login, mientras Playwright esperaba estabilidad del botón. El inicio de sesión compartido usa Enter desde el campo de contraseña para evitar esa dependencia y comprobar el envío por teclado. El caso de presupuesto fija la fecha y verifica el payload completo de save_budget. El caso de sesión reproduce el 401 sobre la consulta de recursos, sin depender de que cesen todas las solicitudes de la página. AGENTS indica cómo seguir los controles por SHA, corregir fallos y registrar dependencias.

## A-007 · Validación de firma de ensayo en Windows · 2026-12-03

El firmador oficial de Tauri generó una firma con versión 2.0.0 para una copia del instalador de staging ya compilado. Una verificación independiente con minisign-verify aceptó el original y rechazó una variante con un byte cambiado. La clave privada de ensayo se retiró tras firmar. El instalador, la firma, la clave pública y el verificador permanecen en almacenamiento local fuera del repositorio. Sin nueva release ni actualización instalada.

Esta evidencia valida la firma del artefacto. Sigue pendiente probar el plugin con un manifiesto HTTPS de staging, rechazar metadatos incompatibles, instalar desde una versión anterior con la misma identidad y verificar rollback. Referencia: [Tauri Updater](https://v2.tauri.app/plugin/updater/).
## B-002 · Alcance de Terreno y contrato de asignación por proyecto (Rol B temporal) · 2026-12-03

- **Rama:** `develop/backend-b002` (sincronizada con `origin/main` `e79f6dc`).
- **Cambios realizados:**
  - `backend/src/core.py`: Agregados `project_assignments(pid)` y `project_assignment_ids(pid)` (exclusivos del propietario) y reforzado `mark_sent(bid)` con `guard_commercial()`.
  - `backend/src/api_server.py`: Expuestos `project_assignments` y `project_assignment_ids` en `ALLOWED`.
  - `API-CONTRACT.md`: Confirmado contrato `A-003` / `B-002` (`project_assignment_ids`, `project_assignments` y `set_project_assignment`).
  - `backend/src/test_workers.py`: Pruebas de aislamiento de `Jefe de Terreno` por objeto y revocación inmediata en sesión activa.
## B-037 · Límite absoluto en sesiones anteriores · 2026-12-04

El commit `8da6a7d` migra las sesiones sin límite absoluto en el SQLite de estado de la API. Conserva como tope el vencimiento que ya tenía cada fila o 30 minutos desde la actualización, lo que ocurra primero. La regresión cubre archivos con y sin la columna, sesiones vencidas y un segundo arranque que conserva los límites ya asignados. Quedan controles de GitHub y revisión de A.

## B-001 · Política real de inactividad, administración de sesiones y revocación (Rol B temporal) · 2026-12-03

- **Rama:** `develop/backend-b001` (sincronizada con `origin/main` `e79f6dc`).
- **Cambios realizados:**
  - `backend/src/api_server.py`: Política de inactividad real de 15 minutos iniciales (`900s`), configurable por el propietario entre `300s` y `1800s` (`set_session_policy`), renovable únicamente ante actividad explícita (`X-SEFEL-User-Activity: 1`) y acotada al plazo absoluto (`1800s`). Agregados endpoints `session_policy`, `set_session_policy`, `active_sessions` y `revoke_session` sin exponer digests ni tokens.
  - `API-CONTRACT.md`: Confirmado contrato `A / B-001` para inactividad y administración de sesiones.
  - `backend/src/test_api.py`, `test_workers.py`, `test_admin_totp.py`: Pruebas de inactividad 900s, renovación por actividad, tope absoluto 1800s, límite de 5 sesiones, administración/revocación remota, TOTP y revocación inmediata en sesión autenticada.

## B-044 · Conciliación de compromisos durante la restauración · 2026-12-04

En `2bf07c2` se reprodujo la aceptación de copias con sobrepagos o con un pago asignado a un compromiso de otro proyecto o categoría. El commit `d86e91d` usa la conciliación exacta del auditor del PR #66 antes de crear la copia previa y las tablas. Conserva la suma de los abonos válidos y excluye gastos anulados del saldo. La copia original se mantiene intacta al rechazar datos incoherentes. Pendiente de controles de GitHub e integración.

## B-005 · API de monitoreo sin conteos comerciales y pruebas MariaDB (Rol B temporal) · 2026-12-03

- **Rama:** `develop/backend-b005` (sincronizada con `origin/main` `e79f6dc`).
- **Cambios realizados:**
  - `backend/src/api_server.py`: Ajustado `system_metrics` según observación de A en `A-005`: se retiraron conteos comerciales de presupuestos y proyectos, manteniendo métricas técnicas reales (`service`, `database`: `audit_revision`, `users`, `locked_accounts`, `pending_workers`; `sessions`: `active_sessions`, `blocked_ips`; `backup`: `available`/`unavailable`; `host_resources`: `unavailable`).
  - `API-CONTRACT.md`: Actualizado contrato `A-005` / `B-005`.
  - `backend/src/test_monitoring.py`: Agregada `MariaMonitoringApiTests` para ejecución real contra MariaDB 11.4 en CI y aserción explícita de ausencia de conteos comerciales (`draft_budgets`, `issued_budgets`, `projects`).

## B-003 · Verificación de D-01, H09, PDF y bloqueo por reglas institucionales (Rol B temporal) · 2026-12-03

- **Rama:** `develop/backend-b003` (sincronizada con `origin/main` `e79f6dc`).
- **Verificación ejecutada:**
  - `test_budget_concurrency`, `test_document_layout`, `test_academic_features`, `test_stabilization`: 24 pruebas SQLite/PDF aprobadas localmente y 11 pruebas `MariaBudgetConcurrencyTests` habilitadas para CI MariaDB 11.4.
- **Bloqueo documentado:** No se modificó el esquema ni se inventaron tasas (gastos generales, utilidades, IVA, vigencia) porque dependen de reglas institucionales exactas aprobadas por el propietario.

## B-004 · Comparador Sodimac con persistencia central MariaDB, API, historial e impacto (Rol B temporal) · 2026-12-03

- **Rama:** `develop/backend-b004` (sincronizada con `origin/main` `e79f6dc`).
- **Cambios realizados:**
  - `backend/src/core.py` y `backend/src/migrate_to_maria.py`: Agregada tabla `price_reference_history` compatible con SQLite y migración a MariaDB (`schema_from_sqlite`), junto con los métodos `record_price_reference`, `price_references` y `evaluate_price_impact`.
  - `backend/src/api_server.py`: Expuestos `price_references`, `evaluate_price_impact` (`business`) y `record_price_reference` (`catalog` + `If-Match`).
  - `backend/src/sodimac_reference.py`: `ControlledSampleSource` (sin red), `normalize_unit_price`, `PriceHistoryStore` y `evaluate_price_impact` sin alterar maestros ni emitidos.
  - `API-CONTRACT.md`: Documentado contrato API de B-004.
  - `backend/src/test_demo_reference.py`: Agregadas pruebas HTTP/RPC y `MariaDemoReferenceTests` para validar persistencia central, normalización, historial e inmutabilidad de emitidos en MariaDB 11.4.
- **Restricción respetada:** Extracción automática externa no autorizada permanece desactivada.

## B-006 · Respaldo, restauración, carga concurrente y pruebas MariaDB 11.4 (Rol B temporal) · 2026-12-03

- **Rama:** `develop/backend-b006` (sincronizada con `origin/main` `e79f6dc`).
- **Cambios realizados:**
  - `backend/src/test_performance_backup.py`: Agregadas pruebas SQLite (`PerformanceAndBackupTests`) y **MariaDB 11.4** (`MariaPerformanceAndBackupTests`, ejecutada en CI cuando `SEFEL_MARIA_TEST_CONFIG` está presente) que verifican `server_backup.backup()`, `.sha256`, `sanitize_business_backup()`, restauración e integridad y 30 lecturas HTTP concurrentes + escritura con `If-Match`.

## B-038 · Referencias positivas fuera de la escala decimal · 2026-12-04

En `2bf07c2`, una conversión positiva que redondeaba a cero podía persistirse como referencia y la evaluación de impacto la rechazaba. El commit `bf577b0` valida el resultado de HALF_UP antes de registrar la referencia. La prueba del umbral conserva `0.0001` cuando corresponde. La prueba RPC comprueba el error 422, la ausencia de nueva entrada y la conservación de la revisión global en SQLite y MariaDB. Quedan los controles de GitHub y la revisión de A.

## B-007 · Mapeo de proveedores, gastos, compromisos y pagos (Rol B temporal) · 2026-12-03

- **Rama:** `develop/backend-b007` (sincronizada con `origin/main` `e79f6dc`).
- **Trabajo realizado:**
  - `backend/docs/B007-MAPEO-ALCANCE.md`: Mapeo verificado de entidades existentes (`contacts`, `set_supplier`, `expenses`, `commitments`, `expense_commitments`, `cost_summary`) y listado exacto de faltantes pendientes de definición (`gastos generales`, FK opcional de proveedor en compromisos, hitos/retenciones).
  - Verificación ejecutada de `test_academic_features` y `test_project_costs` (14 pruebas aprobadas).
- **Bloqueo documentado:** Pendiente `B-003` y definiciones empresariales aprobadas antes de agregar columnas o tablas nuevas.

## A-005 y A-008 · Monitoreo y revocación en Windows · 2026-12-03

En Windows, el cliente de staging compilado desde `82056dc` abrió en WebView2 y autenticó a un Administrador técnico contra FastAPI en loopback con SQLite sintética. El cliente mostró Monitoreo y Sesiones, y el menú omitió Presupuestos. Una segunda instancia nativa con un perfil WebView2 independiente inició como Cargo Mayor. El Administrador técnico revocó esa sesión desde la interfaz y el segundo cliente volvió al inicio de sesión al realizar una consulta.

Pasaron 50 pruebas de frontend, incluida H09. Para el ensayo se utilizó un puerto local alternativo y se ajustaron únicamente la URL, la CSP y las capacidades de staging en la copia de compilación. La evidencia privada, los SHA-256 y el guion se conservaron fuera de Git. Quedan pendientes la validación con MariaDB y dos computadores, las métricas de la VPS y la instalación y reversión del cliente.

La prueba se repitió con MariaDB 11.4.14 en loopback. La migración cotejó 24 tablas sintéticas y FastAPI usó una cuenta limitada al esquema de ensayo. En dos instancias WebView2 del mismo Windows, el Administrador técnico consultó Monitoreo y revocó la sesión de Cargo Mayor. El segundo cliente volvió al inicio de sesión al consultar datos. Sigue pendiente la prueba en dos computadores.

## B-011 · Duplicación de presupuestos · 2026-12-03

Base `1984b24` tras la integración del PR #37. B implementó la propuesta de duplicación en `develop/backend-budget-duplication`, commit `b7f7338`. El borrador se prepara con la fecha explícita y el catálogo vigente en una transacción. El original conserva su revisión, importes y PDF. El contrato se entrega a A para revisión. Revisiones documentales y vigencia corresponden a sus propios requisitos y permanecen abiertas.

## B-034 · Evidencia de los requisitos integrados · 2026-12-04

El commit `86f99cc` actualiza la matriz con base en `main` en `2bf07c2`. Duplicación e historial de precios tienen RPC comprobados. Revisiones, bitácora y recuperación por código tienen operaciones de dominio y requieren habilitación coordinada de API y cliente. Sigue pendiente la integración del transporte y el cliente para importación, comprobantes y adjuntos. La vigencia se revisa en #62 con la regla comercial pendiente en #55.

## B-012 · Importación de recursos CSV y Excel · 2026-12-03

B desarrolla en `develop/backend-resource-import`, con base `1984b24`. El servicio de recursos genera plantillas, valida filas y exige confirmación del mismo archivo antes de asignar códigos institucionales e insertar el lote. Ante un error de fila o una inserción fallida, el catálogo conserva su estado previo. El contrato HTTP queda propuesto en `API-CONTRACT.md`. Siguiente paso con A, acordar el transporte de archivos, la experiencia de revisión y los formatos de partidas y APU. Las revisiones documentales del requisito 18 tienen su propio acuerdo en el issue #51.

B amplió la misma rama y el PR #52 sobre `820a365`. Las plantillas de APU y Partidas agrupan relaciones por referencia interna. La confirmación comprueba que los códigos sigan representando los mismos registros de la vista previa y guarda cada lote completo en una transacción. La restauración aislada conserva la composición, el costo de la partida importada y el PDF emitido anterior. Queda pendiente acordar el transporte HTTP y la presentación de los informes en el cliente.

## B-042 · Edición de cubicación en una revisión · 2026-12-04

En `2bf07c2`, el RPC `add_line` recalculaba el APU al editar la cantidad de una partida ya incluida en una revisión. La prueba reprodujo un cambio de 0,49 a 0,69 en el unitario. El commit `6d07b8c` conserva el precio y la composición guardados. La regresión por RPC verifica la edición, el costo vigente de una partida nueva, el recálculo al duplicar y los importes y el PDF originales. Pendientes los controles de GitHub y el acuerdo de integración en #51.

## B-013 · Bitácora de proyectos · 2026-12-03

B desarrolla el servicio en `develop/backend-project-log` desde `1984b24`. El backend registra observaciones con autor y fecha de servidor, aplica el alcance de proyectos vigente y preserva las entradas mediante disparadores. Las operaciones se documentan para su revisión en el issue #53. La habilitación en la API y el cliente se coordina con A. El issue #55 registra los límites de fechas y transiciones que faltan acordar para cotizaciones vencidas.

## B-014 · Comprobantes privados · 2026-12-03

B desarrolla en `develop/backend-private-receipts` desde `1984b24`. El servicio valida JPEG, PNG y PDF antes de almacenarlos con el gasto y registra autor, tamaño y SHA-256. Revalida la pertenencia a la obra al consultar o descargar y mantiene costos y estados financieros. El issue #57 recoge la integración pendiente de carga y descarga, así como el vínculo de los documentos que correspondan a la obra completa. El requisito 28 de aprobación de gastos tiene su propio flujo.

B amplió el PR #58 desde `820a365`. Los documentos de obra usan el mismo flujo de validación, comprobación de integridad y almacenamiento segmentado que los comprobantes. Conservan su ámbito de proyecto y se consultan con la asignación actual. El ensayo de restauración verifica ambos tipos de archivo y conserva el PDF anterior. Queda pendiente el contrato HTTP del issue #57.

## B-032 · Integridad al reenviar comprobantes y adjuntos · 2026-12-04

Rama `develop/backend-attachment-retry-integrity`, base `2bf07c2`, cambio `ec8d6be`. En `main` un reenvío idéntico podía recibir el ID de un adjunto incompleto. Las pruebas de SQLite y MariaDB comprobaron que el reenvío sano conserva su ID y que el archivo incompleto devuelve un error, con metadatos y costos intactos. Pendiente de revisión e integración por A.

## B-015 · Revisiones de presupuestos · 2026-12-03

B desarrolla en `develop/backend-budget-revisions` desde `1984b24`. El servicio crea una corrección a partir del emitido, conserva el precio unitario y la composición al corregir cantidades y registra el vínculo al padre y al original. El presupuesto original conserva sus datos, importes y PDF. El registro de envío protege la relación de un solo proyecto por familia. Permanecen en revisión el contrato del issue #51, el código visible y la aplicación de una revisión sobre una obra vinculada.
A-004: commit a27236f desde main 2bf07c2. Las tablas financieras de Proyectos usan colores de ambos temas y mantienen importes largos en una línea. En WebView2 local, el panel conservó esas propiedades, dirigió el foco a Cerrar y lo restituyó tras Escape. También se verificaron Tab y Escape en dos formularios de Administración. Datos sintéticos en FastAPI/SQLite. Queda homologar un segundo Windows.


## A-007 · Actualizador nativo en staging · 2026-12-04

Rama `develop/a007-homologacion-actualizador` desde `2bf07c2`. Pasaron la compilación web de staging y `cargo check` con `staging-updater` en Windows GNU. El plugin se registra solo con la identidad de staging. Los comandos de ensayo verifican o instalan desde el manifiesto incorporado al compilar. El cliente exige HTTPS y rechaza redirecciones.

El servidor HTTPS aislado de loopback pasó la comprobación de confianza explícita y su certificado se rechazó con la configuración predeterminada. La CA de ensayo se incorpora únicamente al proceso de staging mediante `SEFEL_STAGING_UPDATER_CA_PEM`, fuera del almacén Windows. El instalador base y el ensayo contra una versión superior siguen pendientes de validación. Este equipo ya tiene SEFEL Staging 2.0.0 instalado. Usar una instancia aislada para instalación y reversión si el paquete comparte su identidad.

Frontend del candidato A-007: ESLint y 50 pruebas de Vitest aprobadas. El Windows actual mantiene una instalación de SEFEL Staging 2.0.0. La sesión no está elevada y no dispone de Windows Sandbox ni herramientas Hyper-V. Separar el ensayo de descarga desde el ejecutable portátil de la actualización instalada y su rollback.

Ensayo nativo A-007, código `a02ff37`: se generaron instaladores Windows GNU/NSIS 2.0.0 y 2.0.1 con firmas de ensayo. El ejecutable 2.0.0 consultó el manifiesto local por HTTPS y devolvió 3 para la versión vigente, 0 al descargar y verificar 2.0.1 y 1 al descargar el mismo paquete con un byte alterado y la firma original. Una URL de descarga HTTP devolvió 1. SHA-256 del paquete válido: `142b79d7e657a8a64222ef97deda2b618ed4333ddc2f224175ef49586584f14a`. SHA-256 del alterado: `fff47c8204afb376704059f0e198686b7508a5781357ae80ace81ce1812f86df`.

Limitaciones: la prueba verificó descarga y autenticidad desde SEFEL portátil. Quedan instalación y reversión con dos versiones y la misma identidad en Windows aislado. El empaquetado terminó con aviso GNU por manifiestos duplicados; la ejecución portátil completó las pruebas. El ensayo no acredita firma Authenticode comercial.

A-007: Windows GNU/NSIS verificó instalación por usuario, actualización firmada mediante HTTPS local de 2.0.0 a 2.0.1 y reversión manual por desinstalación y reinstalación de 2.0.0 con la misma identidad de ensayo. En cada etapa coincidieron la versión del ejecutable y el registro. Se retiró el cliente de ensayo. Queda homologar el canal comercial, su material de firma y la compatibilidad con el backend antes de habilitarlo.
A-004: Proyectos usa superficies y texto adaptados al tema en las tablas financieras y mantiene importes largos en una línea. Pasaron TypeScript, ESLint y 16 recorridos Playwright, incluido el nuevo caso a 900 × 620 con ambos temas y el caso de devolución del foco. Falta corroborar en WebView2.
A-004, commit 9864b77: cliente Tauri Windows GNU ejecutado con WebView2 y FastAPI/SQLite sintética en loopback. El importe largo conservó una sola línea y cambió al color de su tema mediante el selector real. Evidencia privada: SEFEL/A004-projects-native/proyectos-claro.png y proyectos-oscuro.png. Alcance: tablas financieras de Proyectos en este equipo.
A-004: el panel financiero de Proyectos tiene nombre accesible, foco inicial en Cerrar y retorno del foco al salir con Escape. TypeScript y 16 recorridos Playwright aprobados. El teclado del panel actualizado queda pendiente de revalidación nativa.
A-004, dbdd54e: WebView2 verificó foco inicial en Cerrar, Escape y devolución al botón Control Financiero en ambos temas. Cliente GNU compilado desde staging y probado contra FastAPI/SQLite sintética en loopback.
A-004: WebView2 verificó ocho pulsaciones de Tab, Escape y retorno de foco en los formularios Registrar trabajador y Bloquear dirección IP, con Administrador técnico y FastAPI/SQLite sintética en loopback. No se guardaron cambios en los formularios. El segundo equipo Windows sigue pendiente.
A-005: el propietario sintético inició sesión por RUT y abrió Estado operativo en WebView2. Contra FastAPI/SQLite local se comprobó el inventario de una cuenta, cero solicitudes pendientes y respaldo no disponible. Captura privada SEFEL/A005-owner-native/monitor-propietario.png. Pendientes: perfil propietario con MariaDB y métricas de VPS.
A-005: monitor del propietario por RUT verificado en WebView2 con FastAPI y MariaDB 11.4 aislada. La migración sintética conservó las tablas cotejadas. El panel reflejó una cuenta, cero solicitudes pendientes y respaldo no disponible. Captura privada SEFEL/A005-owner-native/monitor-propietario-mariadb.png. Queda verificar las métricas con la configuración real de la VPS.
A-001: el candidato local Windows GNU/NSIS de a49b31b incorpora https://205.234.243.43/v1 y conserva la identidad cl.sefel.desktop. La compilación produjo el instalador y el ejecutable. SHA-256 y metadatos privados en SEFEL/A001-candidato-local. Authenticode informa NotSigned para ambos archivos. Candidato local, pendiente de instalación en segundo Windows, autenticación y autorización de distribución.
A-001: recalculados y cotejados los SHA-256 del EXE y el instalador local. La API respondió SEFEL 1.8.0-rc5 en /health por HTTPS. El EXE comercial creó una ventana; CDP no estuvo disponible en esta compilación, por lo que la pantalla de inicio y su estado de conexión no quedan acreditados en el cliente comercial.
A-001: Windows identificó WebView2Loader.dll ausente en la copia del EXE. Se agregó el cargador del mismo build al directorio privado y al manifiesto. Con ambos archivos, la ventana comercial mostró Iniciar sesión y Servidor Central 1.8.0-rc5 · Conectado. Pendientes: instalación desde NSIS, autenticación y segundo Windows.
A-001: SEFEL-Portable.zip se extrajo en una carpeta de ensayo y ambos archivos (sefel.exe y WebView2Loader.dll) coincidieron con sus originales. SHA-256 del ZIP: 9ec5b6884a40627da5e3718d3470322bfbd6db389cb6fa0e762cd07a5fedb521. Se verificó que el script NSIS generado incorpora y desinstala WebView2Loader.dll. La ejecución del instalador requiere un segundo Windows o una instancia aislada para preservar la instalación comercial existente.
A-001: el ejecutable abierto directamente desde la carpeta recién extraída de SEFEL-Portable.zip mostró Iniciar sesión y Servidor Central 1.8.0-rc5 · Conectado. Validado en este equipo. Quedan autenticación y prueba física de NSIS en otro Windows.
A-003: pasó test_project_assignment_filters_terrain_requests_and_revokes_immediately con MariaDB 11.4 aislada desde la rama de A. Acredita el contrato API y la revocación en la misma sesión. Queda el recorrido con dos clientes Windows nativos.
A-003: dos clientes nativos WebView2 con perfiles separados en un Windows y FastAPI/MariaDB 11.4 aislada. El propietario asignó y revocó Centro comunitario desde la interfaz. La sesión abierta de Terreno vio aparecer y desaparecer el proyecto por actualización periódica y no mostró Edificio municipal. Datos sintéticos. Pendiente repetir en dos equipos físicos.
A-007: en Windows con NSIS por usuario, el servidor HTTPS cortó la entrega del 2.0.1 tras 65.536 bytes. El comando de instalación devolvió 1, el EXE anterior conservó su SHA-256, Windows mantuvo la versión registrada 2.0.0 y el cliente volvió a consultar el manifiesto con éxito. Se retiró la instalación de ensayo.
A-007: se guardó tema claro en el almacenamiento del perfil WebView2 aislado del 2.0.0 y se verificó que la aplicación lo aplicaba antes de actualizar. Tras instalar 2.0.1 con el actualizador firmado por HTTPS, se comprobó el metadato de versión y que el mismo perfil conservaba y aplicaba el tema. Se retiró la instalación de ensayo.

## B-020 · Auditoría de dominio en respaldos lógicos · 2026-12-03

B desarrolla en `develop/backend-snapshot-domain-audit` desde `820a365`. El diagnóstico ahora detecta sobrepago de compromisos e inconsistencias de las extensiones que estén presentes. En una copia lógica de MariaDB 11.4.13, el diagnóstico previo dejó pasar un pago excedido y un segmento de documento fuera de orden. El diagnóstico ampliado detectó ambas inconsistencias y el SHA-256 del archivo examinado se mantuvo. La copia limpia conservó el PDF, el comprobante y el documento de obra.

## B-016 · Comparador manual de proveedores · 2026-12-03

B desarrolla en `develop/backend-supplier-comparison` desde `1984b24`. Las ofertas quedan registradas por proveedor y recurso. El servicio compara dentro de la misma moneda y base, verifica la unidad, calcula el impacto y exige confirmación para cambiar un costo maestro. La edición manual y la selección conservan historial. La evidencia usa datos sintéticos en MariaDB aislada. La activación en la interfaz queda coordinada en el issue #54.

## B-017 · Vigencia de cotizaciones · 2026-12-03

B desarrolla en `develop/backend-quote-validity` desde `0831331`. El plazo inicia en 30 días, se configura con permiso de empresa y queda fijado con fecha explícita al emitir. El PDF del cliente muestra las fechas guardadas. La consulta de vencimientos usa fecha y margen elegidos y conserva el estado del presupuesto y de la obra. Las decisiones sobre fecha inicial, avisos y transiciones permanecen en el issue #55.

## B-018 · Revisión de gastos de Terreno · 2026-12-03

B desarrolla en `develop/backend-expense-approval` desde `820a365`. Los gastos nuevos de Terreno quedan pendientes. Los resúmenes y pagos de compromisos solo incluyen movimientos reconocidos o aprobados. La revisión exige una cuenta distinta del autor, deja historial y revalida el saldo al aprobar. El issue #59 registra las decisiones pendientes sobre reservas, contrato RPC y despliegue coordinado con A.

## Bloqueo de puesta en servicio de la revisión de gastos

Sobre la migración 009, el ensayo con FastAPI y MariaDB 11.4.13 comprobó que un gasto creado por Terreno queda pendiente. La sesión propietaria obtiene 404 al solicitar `review_expense` por RPC. El dominio permite resolver el gasto y conserva su historial. El PR #63 queda en revisión de contrato y cliente en el issue #59.

## B-019 · Reintentos financieros · 2026-12-03

B reprodujo el caso del issue #64 con dos FastAPI y MariaDB aislada. La revisión anterior rechazó el reintento, pero una revisión recién leída permitió duplicar el movimiento. La rama `develop/backend-financial-retries` desde `820a365` conserva el resultado de las altas de gasto y compromiso en la transacción original y revalida permisos al recuperar la confirmación. Falta acuerdo con A para activar la cabecera en el RPC y definir retención.
A-001: package-portable.ps1 generó el ZIP del candidato local y verificó SHA-256 de ambos archivos dentro del paquete. Se comprobó el rechazo de un destino ocupado y de una compilación sin WebView2Loader.dll.
A-001: se recompiló el candidato desde 29afd8e, basado en main c2ca507. El script de empaquetado generó el portable, se cotejó el manifiesto y el ZIP extraído arrancó en Windows. La interfaz mostró Servidor Central 1.8.0-rc5 · Conectado. Pendiente probar NSIS y autenticación en otro equipo.

## Homologación integrada de A · 2026-12-04

A-001: PR #102 integrado en `0e6127c` tras aprobar los siete controles obligatorios. El portable del candidato `29afd8e` abrió en Windows con WebView2 y mostró conexión central a la API 1.8.0-rc5. El instalador NSIS y el portable son artefactos locales sin firma Authenticode. Falta verificar instalación, reversión e inicio de sesión comercial con TOTP en otro equipo.

A-006: sobre `ec13ff4` se aprobaron 25 pruebas Vitest de precisión y H09 y ocho pruebas Python de precisión MariaDB, PDF y estabilidad. El recorrido nativo completo, CSV y el segundo equipo siguen pendientes.

A-006: el build y los 17 recorridos Playwright aprobaron. La descarga de detalle de presupuesto conservó el costo D-01 0,0049000098000049 y el subtotal 0,49 para cantidad 100. La prueba usa respuestas API simuladas con decimales del contrato y verifica los bytes CSV descargados en Chromium. Queda la comparación del mismo presupuesto en WebView2 con MariaDB y su PDF emitido.

A-006: FastAPI y MariaDB 11.4 aislada comprobaron en el mismo presupuesto el costo exacto D-01, el subtotal de 0,49, ambos importes en el PDF emitido y la recuperación del PDF byte por byte tras actualizar el precio maestro. Aprobaron este caso y tres pruebas de documento. Queda homologar la exportación nativa en Windows.

A-006: un cliente de staging existente (SHA-256 D272A0BDEE92B99BA35EB34C2D38E6E350CF7DEA5EAEF9B8A28E8BA0C6A953DD) consultó el detalle de presupuesto en WebView2 contra FastAPI local y un esquema sintético aislado de MariaDB 11.4. Se comprobaron en pantalla el costo exacto D-01 y el subtotal de 0,49. Captura privada en LocalAppData/SEFEL/A006-D01-167da688426e495e9e13799fff4ccee7/d01-webview2.png. Pendientes guardar desde el diálogo Win32 del cliente integrado y contrastar los archivos recuperados.

A-006: el diálogo Win32 del cliente de staging guardó el CSV del mismo presupuesto sintético consultado contra FastAPI y MariaDB 11.4 local. El archivo contiene cantidad 100, costo unitario 0.0049000098000049 y subtotal 0.49. SHA-256 19934E4A6E24E7AB132EEDC5D7F3ABF3DA5D5EB6AC35F3D1423372349348CD3D. Evidencia privada junto a la captura anterior. Falta cotejar la descarga del PDF desde el cliente nativo integrado.

A-006: el cliente nativo de staging descargó el PDF del presupuesto sintético D-01 desde FastAPI y MariaDB 11.4 aislada. El PDF muestra 0,0049000098000049 y 0,49. Su SHA-256 coincide con el documento canónico recuperado por API: 69E60D8E567F207EC55837EC8BFB0D5F59F3CC532A71AC5B5B48281BE6847BC2. PDF y CSV del mismo presupuesto conservados junto a la captura en la carpeta privada de ensayo. Queda repetir el recorrido con la compilación comercial candidata y en el segundo equipo.

A-002: sobre el candidato d0c26f5, cuatro pruebas de integración aprobaron en MariaDB 11.4.14 y un esquema sintético nuevo. Incluyeron migración, conservación del PDF inmutable y actualización v5 con reversión comprobada. La primera ejecución reutilizó un esquema con tablas y se repitió con uno vacío. Falta acreditar el volcado nativo y su restauración en la VPS.

A-002: se exportó el esquema sintético D-01 con mariadb-dump 11.4.14 y se importó el mismo volcado en un esquema aislado vacío. Los 14 disparadores quedaron presentes. El servidor rechazó dos mutaciones del emitido con error 1644 y el PDF recuperado coincidió byte por byte con el descargado por el cliente. El ensayo independiente de definidor bloqueado y permisos directos también aprobó. El volcado y su hash se conservan de forma privada. La acreditación del respaldo comercial de la VPS sigue pendiente.

A-001: se generó un candidato Windows GNU/NSIS desde el código de main b05d026. Las diferencias locales respecto de main se limitaban a PROGRESS.md. Se verificaron el manifiesto, la extracción del portable y los hashes del EXE y WebView2Loader.dll contra el build. EXE e instalador sin firma Authenticode. Artefactos privados en LocalAppData/SEFEL/A001-candidato-b05d026, pendientes de instalación y autenticación en el segundo Windows.

A-001: comprobación externa actual de HTTPS devuelve HTTP 200 en /health y declara SEFEL 1.8.0-rc5. La ruta /v1/health devuelve 404; el cliente consulta primero la raíz /health. Esta comprobación acredita disponibilidad y validación TLS desde este equipo, no autenticación ni compatibilidad funcional completa.

A-001: corrección de la evidencia anterior. El primer build b05d026 utilizó la dirección de ejemplo y no era apto para conexión comercial. Se recompiló mediante build-production.ps1 con el origen HTTPS autorizado. El portable corregido, abierto en Windows, mostró SEFEL 1.8.0-rc5 conectado y el control de segundo factor. Artefactos privados en LocalAppData/SEFEL/A001-candidato-b05d026-corregido. La autenticación y el segundo equipo permanecen pendientes. El primer candidato queda descartado para distribución.

A-001: el comando npm de compilación comercial ahora exige el origen HTTPS y utiliza el mismo script que configura URL, CSP y permiso HTTP. Se rechazó un origen HTTP local; TypeScript y ESLint aprobaron. El instalador corregido se compiló con el script explícito y mostró conexión central.

A-001: se comprobó el comando npm completo con el origen HTTPS autorizado. La primera ejecución detectó que Windows PowerShell 5 no admite ConvertFrom-Json -AsHashtable; se corrigió el comando para utilizar PowerShell 7 (pwsh). La compilación GNU/NSIS posterior terminó correctamente.
## B-051 · Huella del respaldo antes de restaurar · 2026-12-04

B reprodujo dos fallos del importador: aceptaba un SQLite que ya no coincidía con su huella publicada e incorporaba cambios de un WAL ajeno a los bytes verificados. La corrección `acf4344` toma una copia temporal por bloques antes de crear el destino y la usa para todas las comprobaciones y la importación. Se comprobaron en MariaDB 11.4.13 aislada el rechazo sin tablas ni artefactos persistentes y la recuperación de los datos comprobados. Evidencia reproducible en `backend/src/test_migration_artifacts.py`. La regresión completa sobre `67e6f2b` aprobó 302 pruebas. La rama `develop/backend-verify-restore-checksum` actualiza la base al PR #105, que corrigió el falso positivo del control de historial.

## B-052 · Validar vigencias en restauración · 2026-12-04

En `488135a` se importaban períodos con fechas inexistentes o distintos del plazo declarado, vigencias ligadas a borradores y una configuración fuera del calendario. La rama `develop/backend-quote-restore` reutiliza el cálculo de emisión durante la comprobación del respaldo. En `8aacecf` aprobaron 26 pruebas locales en MariaDB 11.4.13, incluido el rechazo de los cuatro casos en destinos vacíos y la recuperación de un emitido del año bisiesto con PDF idéntico. Siguiente acción: verificar la suite de GitHub e integrar.

A-004: Configuración dejó de afirmar una firma institucional no verificada y muestra la versión real tras comprobar conexión. Un servidor incompatible se identifica como tal. El build y la regresión Playwright aprobaron con respuestas simuladas compatibles e incompatibles. Queda inspección nativa.

A-004: compilación nativa de staging 87f94e0 probada en WebView2 contra FastAPI y MariaDB aisladas. Configuración mostró la versión devuelta tras la comprobación y no afirmó una firma institucional. Captura privada en LocalAppData/SEFEL/A006-D01-167da688426e495e9e13799fff4ccee7/settings-webview2.png.
## B-053 · Unidades equivalentes en el comparador · 2026-12-04

En `4f8c2c7`, el RPC rechazaba referencias de g a g y de m³ a m3. El comparador manual marcaba m2/m² y m3/m³ como incompatibles. `3e20992` emplea equivalencias compartidas al calcular precios y conserva los textos de las unidades en el historial. Pasaron 44 pruebas en MariaDB 11.4.13 aislada, incluidas las regresiones de comparación, importación e historial. Rama `develop/backend-price-unit-aliases`, pendiente de controles e integración.

A-001: cinco pruebas locales de servicio API aprobaron, incluyendo normalización HTTPS, rechazo de credenciales y parámetros en la URL, identificación de servicios desconocidos y versiones incompatibles. Se conserva pendiente la homologación física y la compatibilidad funcional con el servidor comercial.

A-001: la comprobación de compatibilidad aceptaba versiones 0.x pese al mínimo anunciado 1.8.0-rc2. Se corrigió el caso y aprobaron las cinco pruebas del servicio API. Las versiones mayores mantienen la política previa, pendiente de contrato explícito para cambios de protocolo.

A-001: el detalle de presupuesto en Reportes consulta líneas cada cinco segundos mientras está activo y al recuperar foco. El editor de Presupuestos conserva su política de revisión H09. TypeScript y cinco pruebas API aprobaron; queda comprobar sincronización con dos clientes.

A-001: el recorrido Playwright comprobó que Reportes refleja un subtotal modificado en la siguiente consulta periódica sin reiniciar. La respuesta fue simulada; permanece la prueba entre clientes nativos independientes y datos reales aislados.

A-001: staging 8102ae5 en WebView2 consultó un presupuesto sintético en FastAPI/MariaDB local. Una sesión API independiente cambió la cubicación con If-Match y Reportes reflejó el subtotal actualizado en 4536 ms. Captura privada en la carpeta A006-D01. Este ensayo usa un cliente nativo y una sesión API en el mismo equipo; faltan dos clientes físicos.

A-001: el estado de conexión del inicio de sesión ahora se actualiza al reintentar, tanto si la conexión falla como si el servidor vuelve a estar disponible. TypeScript y ESLint aprobaron; pendiente una regresión funcional.

A-001: la regresión Playwright verificó que el indicador del login cambia a desconectado tras un fallo simulado y vuelve a conectado al recuperar el servidor y reintentar. El build y los recorridos de regresión aprobaron.

A-002: SSH autorizado recuperado y tarea SEFEL-Backup con último resultado 0. El ensayo del respaldo comercial en instancia aislada sin TCP importó el volcado y contó diez disparadores, pero se detuvo al comprobar definidores ausentes. La instancia temporal se cerró y su directorio fue retirado. No se acredita recuperación comercial; investigar la comparación de identidades y repetir el ensayo.

A-002: el ensayo comercial aislado restauró 23 tablas y 10 disparadores de la copia identificada. El definidor fue recreado bloqueado con permisos directos en la instancia aislada; quedaron cero ausentes. La emisión sintética funcionó y actualización y borrado fueron rechazados con SQLSTATE 45000. La importación tardó 1,02 s. La copia no contenía PDF, por lo que su recuperación no se acreditó en este ensayo. Se corrigieron para el ensayo el separador de salida MariaDB y la columna budget_id; no se alteró el esquema comercial.

A-002: se repitió el ensayo aislado con la copia comercial verificada más reciente de las tres identificadas, fechada 01-12-2026. La restauración tardó 1,02 s y mostró 24 tablas, diez disparadores y cero definidores ausentes tras crear la identidad bloqueada. Emisión sintética y rechazo de actualización y borrado aprobaron. La copia tampoco contenía PDF. Falta comprobar la política y recuperación del respaldo periódico actual.

A-002: la tarea programada SEFEL-Backup usa database.json y el esquema sefel_main. El proxy comercial apunta a 127.0.0.1:8769 y su tarea usa maria-runtime.json con sefel_2_0_prod. Por tanto, el resultado exitoso de la tarea no acredita respaldo periódico del esquema comercial activo. No se cambió la configuración. Prioridad P0: identificar o configurar una copia periódica del esquema correcto y restaurarla antes de afirmar cobertura.

A-002: inventario de solo lectura posterior a recuperar SSH confirmó que el upstream comercial 8769 y MariaDB 3307 escuchan en loopback. El backend usa sefel_2_0_prod, cuenta MariaDB distinta de root, TOTP configurado y códigos automáticos. No se observaron permisos amplios en los archivos de configuración, clave y sesión examinados. La tarea HTTPS tiene disparador de arranque. No se verificaron todos los permisos efectivos ni la restauración del respaldo periódico comercial.

A-002: consulta de solo lectura de privilegios de la identidad configurada para el backend comercial en 127.0.0.1. Se observó USAGE global y SELECT, INSERT, UPDATE y DELETE sobre sefel_2_0_prod. Esta comprobación cubre la identidad y el host configurados; no acredita privilegios heredados de roles ni otras identidades.

A-002: la identidad MariaDB del backend comercial no tiene roles asignados, concesiones directas por tabla ni concesiones de esquema fuera de sefel_2_0_prod, según las tablas de permisos consultadas para su host configurado.

A-002: conexión TLS validada externamente con TLS 1.3; el certificado vigente de Let's Encrypt vence el 10-12-2026 a las 13:32:09 UTC. El registro reciente de Caddy contiene eventos de renovación y ninguna línea coincidente con errores de certificado en las últimas 300 líneas. Esto no demuestra una renovación futura ni sustituye vigilar su fecha.

A-002: el directorio de la copia comercial verificada más reciente tiene herencia de permisos desactivada y no presenta entradas de concesión para Everyone, usuarios autenticados o usuarios estándar. La copia data del 01-12-2026 y ocupa 61.837 bytes. Esto no acredita copia externa ni respaldo automático del esquema comercial.

A-002: el volumen de C:\SEFEL informó 9,98 GiB libres durante la auditoría. Las tareas del backend comercial y HTTPS aparecieron en ejecución. SEFEL-Backup informó resultado 0 y próxima ejecución el 05-12-2026 a las 03:00, pero apunta al esquema anterior según la comprobación registrada.

A-001: en staging nativo aa81f94 se detuvo y reinició exclusivamente el backend aislado local. El indicador del login pasó de conectado a desconectado y volvió a conectado al reintentar desde WebView2. La compilación GNU/NSIS terminó correctamente.
## B-054 · Atribución de bitácora · 2026-12-05

La rama `develop/backend-project-log-authorship` conserva la cuenta de escritura incluso cuando dos trabajadores comparten el nombre visible. `3acaa6f` probó 33 casos de bitácora, migración, restauración y descarga empresarial en MariaDB 11.4.13 aislada. El ensayo adicional abrió la base actualizada con el backend anterior, escribió una observación y comprobó que el exportador actual recuperó ambas entradas. La copia empresarial conserva nombre y texto y omite la cuenta. Siguiente acción: verificar los controles de GitHub y coordinar la puesta en servicio en #53.

## B-055 · Integridad de comprobantes y documentos · 2026-12-05

Se reprodujeron descargas con nombres, tipos declarados y secuencias de fragmentos incoherentes en `3029e8f`. `ccf9571` comparte la comprobación de metadatos y contenido entre lectura, reintentos, diagnóstico y restauración. La rama `develop/backend-attachment-integrity` pasa a validación en MariaDB aislada y en GitHub. El transporte al cliente se coordina en #57.

## B-056 · Presupuestos, PDF y obras restauradas · 2026-12-05

En `609add3` se restauraron PDF y proyectos vinculados a borradores, y un PDF mayor al límite llegó al copiado de filas. El backend aceptaba descargar texto archivado con una huella correcta. La rama `develop/backend-issued-pdf-integrity` aplica la comprobación antes de cambiar el destino. La corrección `075325d` conserva la familia de revisión y los bytes del PDF válido. Un PDF válido de 17.000.448 bytes también alcanzaba el copiado con el límite de paquete predeterminado. La comprobación anticipada rechazó ese archivo sin tablas con 16 MiB y lo restauró byte por byte con 64 MiB. Siguiente acción: verificar los controles de la rama.

## B-057 · Unidades equivalentes en el catálogo · 2026-12-05

Sobre `c569a95`, un APU en m2 no podía vincularse a una Partida m² importada. Las grafías de área y volumen también ocultaban duplicados en Recursos y APU. La corrección `9b14ac4` aprobó 63 pruebas de importación, ofertas y referencias en MariaDB 11.4.13 aislada. Un recorrido adicional importó un APU XLSX y una Partida CSV, vinculó otro APU por RPC y comprobó el costo exacto 0,750006. Rama `develop/backend-catalog-unit-aliases` para validación en GitHub y coordinación de transporte en #98.

## B-058 · Conciliación de confirmaciones financieras · 2026-12-05

En `4f4e5f1` una confirmación con el ID de otro gasto o compromiso de la misma cuenta y obra podía devolver ese ID. La importación admitía el ID cruzado o una huella distinta. `2eb30b4` reconstruye la huella desde los datos registrados y la coteja al recuperar la confirmación, auditar y restaurar. Se verificaron en MariaDB 11.4.13 el rechazo antes de crear tablas, el rechazo de un movimiento ausente y la recuperación de un reintento válido posterior a una anulación. Rama `develop/backend-financial-confirmation-integrity` pendiente de controles y de coordinación de transporte en #64.

## B-059 · Revisiones de gastos al restaurar · 2026-12-05

En `b185ea2` cuatro respaldos sintéticos permitían importar una aprobación propia, una aprobación sin responsable, una revisión pendiente en una obra finalizada o un gasto rechazado y anulado. `94bebf4` reutiliza las condiciones del flujo de revisión para auditar y comprobar el respaldo. El ensayo conserva el saldo válido y el historial de retiros en obras finalizadas. Rama `develop/backend-expense-review-integrity` en validación con MariaDB aislada y GitHub.

## B-060 · Confirmaciones de reintento en respaldos · 2026-12-05

El RPC de respaldo empresarial en `3134545` entregaba las confirmaciones de gasto y compromiso ligadas a cuentas retiradas del archivo. `b6486dd` comprobó mediante FastAPI y MariaDB 11.4.13 que la descarga y su restauración conservan ambos movimientos y sus importes. El respaldo completo y la base de origen mantienen sus confirmaciones. Pasaron 25 pruebas locales. Rama `develop/backend-business-backup-confirmations` pendiente de controles e integración.

## B-061 · Vigencia de las sesiones antes de ejecutar operaciones · 2026-12-05

En `8602f1d`, cuatro solicitudes sintéticas obtuvieron 200 al vencer o revocarse la sesión mientras se abría el almacén. `820374e` confirma su vigencia antes de ejecutar la operación y responde 401 en los cuatro casos. La actividad solo se renueva si la segunda comprobación pasa. Pasaron 41 pruebas locales con MariaDB 11.4.13 aislada y SQLite de pruebas. Rama `develop/backend-session-dispatch-validation` pendiente de controles e integración.

## Verificación de las integraciones de B-051 a B-061 · 2026-12-05

El tablero enlaza los once PR integrados y los commits presentes en main. Los acuerdos transversales siguen en sus issues. La corrección de sesiones B-061 se integró en `7dd3c08` con 41 pruebas locales, 329 pruebas de backend en GitHub Actions y los siete controles obligatorios aprobados.

## B-062 · Validación de la bitácora al restaurar · 2026-12-05

El importador de `48b9e2b` aceptó tres SQLite sintéticos con una observación vacía, una fecha imposible o un responsable vacío. `bd727c3` rechaza los tres casos antes de crear tablas o publicar un informe de restauración. El ensayo conserva las entradas anteriores a la atribución de cuenta y las entradas recientes, incluidos autor, fecha y texto. Pasaron 31 pruebas locales con MariaDB 11.4.13 aislada y SQLite de pruebas. Rama `develop/backend-project-log-restore` pendiente de controles. El contrato con el cliente sigue en [#53](https://github.com/bastiiiuuu/SEFEL/issues/53).

A-001: corregido el restablecimiento de dirección en desarrollo. El reintento usa la URL restablecida en vez del valor anterior del estado React. TypeScript aprobó; queda una prueba funcional de la ruta de desarrollo.

A-001: Playwright en Vite de desarrollo verificó que Restablecer sustituye una URL personalizada y consulta el origen predeterminado, sin volver a usar la dirección anterior. La respuesta de salud fue simulada.
## B-063 · Ofertas y costos de catálogo al restaurar · 2026-12-05

En `58d49d6`, dos respaldos sintéticos con un costo o proveedor distinto de la oferta elegida se importaron a MariaDB. `6de2b3a` comparte la comprobación entre auditoría, migración y provisión. El respaldo válido conservó el historial y el PDF emitido tras editar la unidad y retirar al proveedor. Pasaron 35 pruebas locales en MariaDB 11.4.13 aislada y SQLite. Rama `develop/backend-supplier-price-restore` en validación. La exposición del comparador sigue en [#54](https://github.com/bastiiiuuu/SEFEL/issues/54).

## A-005 · Alcance de la indicación de respaldo · 2026-12-05

El monitor aclara que detectar un respaldo y su archivo de checksum no acredita integridad, alcance ni restauración. Pasaron 53 pruebas Vitest, TypeScript y ESLint, incluida la prueba de interfaz para un respaldo visible. La comprobación operativa del respaldo comercial y la homologación nativa siguen pendientes. Rama local `fix/a-monitoreo-respaldo`.

La regresión Playwright confirmó el aviso en Administración con una respuesta API simulada; también pasaron los demás recorridos de la suite. Esto no acredita el comportamiento del servidor comercial ni sustituye la inspección en WebView2.

El 05-12-2026 la compilación nativa de staging aprobó. Una variante local apuntó a una API sintética en loopback: WebView2 mostró el respaldo, el checksum presente y el aviso íntegro. Captura privada en `A-monitor-native/monitor-native.png`; no acredita el estado del respaldo comercial.

A-002: el 07-12-2026 se validó externamente el certificado HTTPS comercial con la cadena de confianza del equipo. La conexión negoció TLS 1.3 y el certificado presentado vence el 13-12-2026 a las 21:42:17 UTC; su vencimiento es posterior al certificado observado el 05-12. Esto acredita el certificado servido en esa consulta, no futuras renovaciones.

A-002: consulta HTTPS de solo lectura a `/health` el 05-12-2026 devolvió HTTP 200 y `1.8.0-rc5`. La ruta `/v1/health` devolvió 404; el cliente consulta primero `/health`. La etiqueta no identifica por sí sola el commit desplegado ni acredita el funcionamiento de autenticación o respaldos.
## B-064 · Vigencia en la auditoría y la restauración · 2026-12-05

En `aa1cab7`, la auditoría dio un resultado limpio para un respaldo con un plazo fuera del calendario que la restauración rechazaba. `8b1ffd9` aplica a ambos controles las reglas del dominio. La auditoría informa el hallazgo sin escribir en la fuente. Pasaron 21 pruebas locales en MariaDB 11.4.13 aislada y SQLite. La rama `develop/backend-quote-audit-consistency` queda en validación. El flujo HTTP y su cliente siguen en [#55](https://github.com/bastiiiuuu/SEFEL/issues/55).

## B-065 · Unidad de las partidas al duplicar · 2026-12-05

En `a5a2567`, el RPC copió una cantidad de un presupuesto en m² a una partida de catálogo expresada en m³. `852d7a7` comprueba la unidad de cada partida dentro de la transacción. Las grafías equivalentes se aceptan. Un cambio incompatible devuelve 422, revierte el borrador y conserva las partidas y el PDF del emitido. Pasaron 41 pruebas locales con MariaDB 11.4.13 aislada y SQLite. La coordinación con el cliente se registra en [#127](https://github.com/bastiiiuuu/SEFEL/issues/127).

## B-066 · Dependencias del catálogo en la confirmación de importación · 2026-12-05

En `b7e24d8`, el resumen original permitía importar un APU tras cambiar el precio de su recurso o importar una partida tras cambiar la composición del APU enlazado. `e0a3926` incluye esas dependencias en el resumen y las vuelve a leer dentro de la confirmación. Los dos casos se rechazan sin altas parciales. Una vista previa nueva confirma con éxito aunque cambie un registro ajeno al lote. Pasaron 40 pruebas locales con MariaDB 11.4.13 aislada y SQLite. El transporte HTTP y la interfaz siguen en [#98](https://github.com/bastiiiuuu/SEFEL/issues/98).

## A-002 · Preparación local del respaldo nativo · 2026-12-07

En `develop/a-respaldo-nativo` se prepara un volcado MariaDB local con validación de esquema, ACL, cuenta y motores visibles, publicación de SHA-256 y rechazo de fallos sin publicar marca. Pasaron seis pruebas negativas en Windows y se restauró un volcado sintético de MariaDB 11.4.14 en otra instancia sin TCP: datos, vista, rutina, evento y disparador funcional. Un primer intento en otro esquema de la misma instancia detectó referencias cualificadas al esquema de origen; no utilizar ese método con datos comerciales. No se instaló ni programó nada en la VPS. Faltan autorización, cuenta y permisos de respaldo comerciales, demostración con una copia real, retención, copia externa y monitoreo.

A-002: se añadió una reserva exclusiva por destino para impedir dos respaldos simultáneos. Siete pruebas negativas aprobaron, incluida la concurrencia; dos volcados secuenciales funcionaron con MariaDB sintética. El archivo de reserva persiste sin contener credenciales. No se ha configurado ninguna tarea en la VPS.

A-002: la preparación local ahora exige las cinco concesiones directas de lectura de tablas, vistas, disparadores, eventos y rutinas en MariaDB 11.4. Se rechazaron cuatro cuentas sintéticas con una concesión faltante y una tabla MyISAM real antes de volcar; la cuenta sintética autorizada generó el archivo. Ocho pruebas negativas aprobaron. El resultado sigue sin acreditar cobertura comercial ni autorización de despliegue.

A-002: el último volcado sintético generado con la comprobación de permisos se restauró en otra instancia MariaDB sin TCP. Se cotejó SHA-256 y se verificaron datos, vista, rutina, evento y ejecución del disparador. La prueba usa datos sintéticos y no acredita el respaldo comercial.

A-002: el 07-12-2026 se restauró un volcado nativo de un esquema SEFEL sintético en una instancia MariaDB 11.4.14 sin TCP. Coincidieron los conteos de 37 tablas y los 22 disparadores; el PDF conservó su SHA-256 y un intento de editar líneas de un emitido fue rechazado. El ensayo no verificó autenticación ni sustituye la recuperación de un respaldo comercial.

A-002: en una segunda restauración sintética sin TCP se comprobó además que el material de autenticación del propietario coincide con su contraseña de ensayo mediante PBKDF2. Es una verificación de credencial restaurada, no una prueba de inicio de sesión de la aplicación ni de producción.

A-002: en otra restauración SEFEL sintética sin TCP, FastAPI TestClient autenticó al propietario restaurado y consultó recursos. Se utilizó un adaptador de ensayo mediante pipe Windows para conectar PyMySQL a la instancia aislada; no se alteró el código de la aplicación ni se verificó producción. La prueba volvió a cotejar 37 tablas, 22 disparadores, PDF y rechazo de edición.
## A-009 · Cliente de duplicación de presupuestos · 2026-12-07

La rama local `develop/a-duplicar-presupuesto` incorpora fecha explícita, captura de revisión global y apertura del borrador devuelto. Ante resultado incierto exige consultar y revisar los registros nuevos antes de reintentar; 409 exige recargar y 422 presenta el rechazo del servidor. Pasaron TypeScript, ESLint, 56 pruebas Vitest y siete pruebas focalizadas tras ampliar la comprobación del encabezado If-Match. Pendiente: integración con FastAPI y MariaDB aisladas, H09, PDF histórico, pruebas nativas y regresión completa. No se ha publicado. La comprobación manual no garantiza idempotencia después de cerrar la aplicación.

A-009: el 07-12-2026 dos pruebas de backend aprobaron con MariaDB 11.4.14 aislada, incluidos 409, rechazo por catálogo y conservación del PDF. En WebView2, FastAPI y MariaDB sintética, la interfaz duplicó un emitido, abrió un borrador con código propio y precio actualizado, y el PDF original conservó su SHA-256. Captura privada `A009-duplicacion-aislada/duplicacion-native.png`. Falta probar los rechazos y la recuperación de respuesta incierta desde el cliente nativo, además de la regresión integrada.

A-009: en WebView2 contra FastAPI y MariaDB aisladas se comprobaron 409 por revisión obsoleta y 422 por recurso inactivo sin crear otro borrador. Un proxy local descartó deliberadamente la respuesta después de una escritura exitosa: la aplicación bloqueó el reintento y mostró la copia al consultar nuevamente. Se detectó además un diálogo desplazado; el centrado corregido pasó la regresión a 820×520 con y sin movimiento reducido. La recompilación nativa confirmó el diálogo centrado y visible; la captura privada es `A009-duplicacion-aislada/respuesta-incierta-native.png`. Pendiente revisión final del contrato y de la compatibilidad comercial.

A-009: pasaron 14 pruebas H09 y duplicación sobre MariaDB 11.4.14 aislada, además de 57 pruebas Vitest y la regresión de interfaz. La compatibilidad del backend comercial con el RPC sigue sin acreditar; la etiqueta de `/health` no identifica el commit desplegado. No publicar ni activar el cliente comercial hasta homologar ambos componentes.

A-009: tras integrar main en la rama de trabajo aprobaron TypeScript, ESLint, 58 pruebas Vitest y la regresión Playwright, incluido el centrado del diálogo. La prueba nativa anterior usó API y MariaDB aisladas, no el backend comercial.

## A-010 · Protección local de altas financieras · 2026-12-07

La rama `develop/a-alta-financiera-segura` conserva un marcador sin datos del movimiento antes de enviar gastos y compromisos. Si la respuesta es incierta, bloquea nuevas altas del mismo tipo, cuenta y proyecto en ese perfil hasta consultar y revisar movimientos; el marcador persiste al reiniciar. TypeScript, ESLint, 60 Vitest y regresión Playwright aprobaron con API simulada. La solución no garantiza idempotencia entre equipos, perfiles o tras limpiar almacenamiento; sigue pendiente el contrato servidor de #64 y la prueba nativa con pérdida de respuesta real.

A-010: WebView2, FastAPI y MariaDB 11.4.14 aisladas verificaron gastos y compromisos cuando un proxy descartó la respuesta después de escribir. El cliente bloqueó el reintento, conservó el aviso al reabrir el formulario y mostró el movimiento registrado tras consultar; se comprobó un único registro por operación. Captura privada `A009-duplicacion-aislada/financial-uncertain-native.png`. Sigue pendiente idempotencia entre equipos y sesiones en el servidor (#64).

A-010: el marcador se separó también por origen de API para evitar mezclar entornos. TypeScript, ESLint, 60 Vitest y la regresión Playwright volvieron a aprobar. La prueba nativa anterior verificó el flujo con el mismo entorno y marcador previo; queda volver a validar la versión final en WebView2.

A-010: la versión con marcador por servidor se recompiló y volvió a aprobar en WebView2 con FastAPI y MariaDB aisladas. Tras perder respuestas de gasto y compromiso se bloquearon reintentos y se consultaron los registros creados. No demuestra idempotencia entre dispositivos.
A-009: el cliente muestra una explicación específica y bloquea el reintento cuando la API responde 404 al método de duplicación. Probados TypeScript, ESLint, 59 Vitest y regresión Playwright con respuesta simulada. El backend comercial activo 31e8705 no incluye el RPC; esta mejora no habilita su distribución antes de homologar el servidor actualizado. Rama local `fix/a-compatibilidad-duplicacion`.

A-010: tras sincronizar main aprobaron TypeScript, ESLint, 61 Vitest y la regresión Playwright. La protección local no reemplaza la idempotencia coordinada con B.

A-010: GitHub no registró ejecuciones de Actions para el SHA `44c6b62` ni para el merge temporal del PR #134; los cuatro workflows figuran activos. Los siete controles siguen obligatorios. No se modifica la protección ni se integrará sin resultados reales. Investigar el origen del evento y continuar trabajo local independiente.

A-010: la revisión de movimientos presenta categoría, cuenta, fecha de registro y referencia cuando existe. La regresión Playwright verificó que el marcador persiste al recargar y volver a autenticarse con datos simulados. TypeScript, ESLint y 61 Vitest aprobaron. La revisión no constituye idempotencia entre dispositivos.

A-010: para el head `5bfb53b` del PR #134, GitHub registró `startup_failure` en Backend CI y Secret scan antes de iniciar jobs. No hay resultados reconocidos de las comprobaciones obligatorias; no se integra el PR hasta que se ejecuten y aprueben. No se ha identificado la causa de infraestructura.

A-002: el 07-12-2026 se recuperó SSH con la regla autorizada. Una consulta de solo lectura informa que `SEFEL-Backup` está disponible y que su última ejecución fue a las 03:00:01 con código 0. La tarea conocida respalda `sefel_main`, por lo que ese resultado no acredita un respaldo de `sefel_2_0_prod`. La instalación del respaldo comercial sigue pendiente de autorización específica, retención y destino externo.

A-010: la protección ahora considera inciertos los estados HTTP no reconocidos, incluidas redirecciones y respuestas 425 o 499, en vez de permitir un reintento inmediato. Se mantienen los rechazos conocidos; aprobaron dos pruebas unitarias y ESLint. La protección sigue siendo local al cliente y no sustituye la idempotencia del servidor.

A-010: para `4673c10` aprobaron TypeScript, ESLint y la suite completa de Vitest (61 pruebas). La homologación entre equipos sigue pendiente.

A-010: el 09-12-2026 el PR #134 se integró mediante `c0a06e5` tras verificar en `d12d380` las siete comprobaciones obligatorias y la protección de main. La idempotencia entre clientes y la homologación física siguen pendientes.

A-010: una regresión Playwright con API simulada devolvió HTTP 425 tras el envío de un gasto. El formulario bloqueó el reintento incluso tras recargar y permitió continuar solo después de consultar y confirmar la revisión; el ensayo observó un único envío. La suite completa de regresión y la compilación web aprobaron. Esta prueba no acredita idempotencia entre equipos.

A-009: la duplicación también trata como inciertos los estados HTTP no reconocidos y bloquea otro envío hasta revisar los presupuestos nuevos; conserva el tratamiento explícito de 404, 409 y 422. Aprobaron ocho pruebas unitarias relacionadas, TypeScript y ESLint. La revisión se mantiene en memoria y no garantiza idempotencia tras cerrar la aplicación o entre equipos.

A-009: se añadió un marcador local por servidor, cuenta y presupuesto de origen antes del envío. Tras volver a abrir el componente, exige consultar y confirmar la revisión; si no puede guardar el marcador, no envía la operación. Se guardan solo identificadores de referencia, sin datos empresariales. Aprobaron 64 pruebas Vitest, TypeScript y ESLint de archivos afectados. Falta homologación nativa y la idempotencia entre equipos sigue dependiendo del servidor.

A-009: una prueba adicional confirmó que un marcador dañado bloquea la duplicación y evita enviar la operación. Aprobó la suite del diálogo y TypeScript; la verificación usa almacenamiento simulado.

A-009: el 10-12-2026, la compilación nativa de homologación desde `4eb3b58` se probó en WebView2 con FastAPI y MariaDB 11.4.14 sintéticas en loopback. Un proxy descartó la respuesta después de crear una copia; tras recargar y volver a ingresar, el cliente bloqueó el reintento y mostró la copia al consultar. Se observó una sola creación. Evidencia privada `A009-duplicacion-aislada/respuesta-incierta-persistente-native.png`. No acredita idempotencia entre dispositivos ni compatibilidad comercial.

A-002: el 10-12-2026 la conexión HTTPS validada negoció TLS 1.3 y el certificado comercial presentado vencía el 13-12-2026 a las 21:42:17 UTC. En las últimas 300 líneas del registro específico de Caddy se hallaron 11 errores que mencionaban TLS o certificados, fechados entre el 26 y el 30 de noviembre; no se inspeccionaron datos de otros servicios. Esto no acredita renovación futura ni ausencia de errores fuera de esa muestra.

A-009: se verificó con almacenamiento simulado que el marcador de una cuenta no se reutiliza ni elimina al abrir el diálogo con otra. Esta separación protege el contexto local, pero tampoco impide que otra cuenta o equipo repita la operación; la idempotencia debe implementarse en el servidor.

A-002: se corrigió una indicación ambigua de puesta en marcha que sugería restaurar en otro esquema sin exigir otra instancia y no distinguía el respaldo lógico del nativo. El procedimiento remite ahora al runbook de recuperación nativa y a las condiciones aún pendientes para producción. No se modificó la VPS.

A-009: el PR #135 se integró el 10-12-2026 mediante `9279bc1` tras aprobar los siete controles obligatorios en `53d6d1e`. La compatibilidad con el backend comercial y la homologación entre equipos siguen pendientes; no se publicó ni desplegó una versión comercial nueva.

A-002: una prueba local confirmó que un volcado vacío con código de salida cero no publica SQL ni marcador SHA-256. Las nueve pruebas Windows del respaldo nativo aprobaron con ejecutables simulados; no se ejecutó el respaldo comercial ni se acredita una restauración real nueva.

A-001: Configuración dejó de afirmar compatibilidad completa de API a partir de la etiqueta de `/health`, que no identifica el commit ni acredita cada función. La regresión Playwright comprobó el mensaje y la compilación web; ESLint aprobó el archivo modificado. No cambia el contrato ni la lógica de conexión.

A-001: el mismo mensaje se corrigió en el comprobador de conexión del inicio de sesión. La regresión Playwright comprobó recuperación tras desconexión y el mensaje de alcance en login y Configuración; ESLint aprobó ambas pantallas.

A-002: el PR #136 se integró el 10-12-2026 mediante `cf5e2fa` tras aprobar los siete controles obligatorios en `4282f94`. La preparación del respaldo comercial sigue pendiente de autorización y de la restauración real correspondiente.

A-005: el panel operativo consulta nuevamente cada cinco segundos mientras está abierto y visible, y al reconectar. En Playwright con API simulada se observó una consulta periódica y que no continuó después de cambiar de pestaña. La regresión completa, la compilación web y ESLint del panel aprobaron; falta medir carga y homologar contra el servidor autorizado.

A-005: se corrigió la actualización al recuperar foco o conexión incluso si la consulta aún figura como reciente. La prueba del componente simuló ambos eventos y verificó nuevas consultas; TypeScript y ESLint aprobaron. No se acredita el comportamiento físico en otro equipo.

A-005: el 10-12-2026, diez consultas secuenciales autenticadas a `system_metrics` en FastAPI y MariaDB 11.4.14 aisladas por loopback tuvieron una mediana de 80,2 ms y un máximo de 90,5 ms. Es una muestra local pequeña, no una prueba de carga, una medición de VPS ni una validación del intervalo con usuarios simultáneos.

A-005: el sondeo periódico se detiene tras un rechazo 401 o 403 para no repetir solicitudes sin autorización. Una prueba del componente simuló 403 y comprobó que no se ejecutó otra consulta durante el intervalo; TypeScript y ESLint aprobaron. El servidor continúa siendo responsable de aplicar los permisos.

A-005: una prueba del componente simuló la ventana sin foco y confirmó que no se ejecutó otra consulta durante el intervalo periódico. Al recuperar el foco se mantiene la consulta explícita ya verificada; la prueba no sustituye una medición física en WebView2.

A-005: el PR #137 se integró el 10-12-2026 mediante `411d7df` tras aprobar los siete controles obligatorios en `d6cbdc3`. La detención del sondeo ante 401/403 se conserva en un commit local posterior y aún no está integrada.

A-005: tras simular un 403, la prueba confirmó que una actualización manual exitosa vuelve a habilitar el sondeo periódico. La suite del panel y ESLint aprobaron con API simulada; no se alteraron permisos del servidor.

A-001: dos pruebas Windows con archivos sintéticos verificaron que el empaquetador portable conserva los bytes del ejecutable y WebView2Loader, rechaza sobrescribir un ZIP existente y no publica uno cuando falta el cargador. No son una instalación ni homologación de un paquete comercial.

A-001: el 10-12-2026 la copia local de `release_production/131d11d` coincidió con su manifiesto SHA-256 en los cuatro archivos. El ZIP pasó la comprobación de integridad y sus dos entradas coincidieron en bytes con el EXE y WebView2Loader locales. No acredita la copia descargada por otra persona, firma de editor ni compatibilidad con el backend actualizado.

A-001: el 10-12-2026 se descargó sin autenticación el portable de la Release pública `v2.0.0-131d11d`: 9.214.030 bytes y SHA-256 coincidente con el manifiesto local. No acredita la copia transferida por disco, la instalación en otro Windows ni la compatibilidad con un backend actualizado.

A-001: el cliente valida la forma y los tipos de la respuesta de salud antes de interpretar la versión. Una respuesta malformada produce un mensaje controlado en lugar de una excepción de propiedades; las pruebas del servicio, TypeScript y ESLint aprobaron. No cambia el contrato API.

A-005: el PR #138 se integró el 10-12-2026 mediante `eba459d` después de aprobar los siete controles obligatorios en `5d1056c`. La medición de carga y homologación nativa contra el servidor autorizado continúan pendientes.

A-001: la regresión Playwright comprobó que una respuesta `/health` con versión numérica presenta un error de estado inválido y mantiene visibles los campos de ingreso. La suite de interfaz y la compilación web aprobaron con API simulada.

A-001: el 10-12-2026 se compiló el cliente nativo de homologación desde `70d8f0d`. En WebView2, una API simulada en loopback devolvió una versión numérica; el login informó la respuesta inválida y conservó visibles ambos campos. Evidencia privada `A009-duplicacion-aislada/health-invalida-native.png`. No se accedió al servidor comercial para este ensayo.

A-001: el PR #139 se integró el 10-12-2026 mediante `9251431` tras aprobar los siete controles obligatorios en `70d8f0d`. Continúa pendiente la homologación comercial en otro computador.

A-008: una respuesta 401 tardía de una sesión anterior ya no borra el token de una sesión nueva ni dispara su expiración; tampoco aplica a la nueva sesión la revisión global de una respuesta antigua. La prueba del servicio reprodujo el cambio de token antes de recibir el 401; TypeScript y ESLint aprobaron. Falta homologación entre clientes físicos.

A-008: se descarta también una respuesta exitosa de una sesión anterior si el token cambió antes de recibirla. Las pruebas simularon respuesta exitosa tardía, 401 tardío y 401 de la sesión vigente; pasaron junto con las pruebas del proveedor de autenticación, TypeScript y ESLint. No sustituye la autorización del servidor.

A-008: el servicio de cierre remoto conserva un token posterior cuando la respuesta de logout corresponde al token anterior. Se probó ese orden en el servicio API; queda revisar la coordinación de operaciones concurrentes en AuthProvider antes de considerar el flujo completo protegido.

A-008: AuthProvider conserva usuario, token y caché de una sesión establecida mientras terminaba un cierre anterior. La prueba del proveedor y la del servicio aprobaron junto con TypeScript y ESLint. El ensayo usa respuestas simuladas; no acredita dos computadores físicos.

A-008: la suite completa aprobó 75 pruebas Vitest y ESLint. La protección aún debe cubrir un inicio de sesión que esté en curso cuando finaliza un cierre anterior; no publicar el bloque hasta reproducir y resolver ese orden de operaciones.

A-008: el proveedor rechaza un nuevo inicio mientras está pendiente el cierre anterior, con un mensaje para esperar. La prueba reprodujo la solicitud concurrente y comprobó que no se envía otro login; las pruebas relacionadas, TypeScript y ESLint aprobaron. Queda validar la regresión completa y el cliente nativo.

A-008: para `7e4025f` aprobaron 76 pruebas Vitest, ESLint, compilación web y regresión Playwright completa. La homologación del orden concurrente en WebView2 sigue pendiente.

A-008: el 10-12-2026 WebView2 con FastAPI y MariaDB 11.4.14 aisladas inició sesión, dejó una consulta en espera, cerró e inició otra sesión. Un proxy devolvió después 401 a la consulta anterior; la sesión nueva permaneció abierta. Evidencia privada `A009-duplicacion-aislada/session-late-native.png`. El ensayo usa un solo Windows y no acredita la homologación física entre equipos.

A-008: se cubrió también el cambio de sesión mientras se lee el cuerpo de una respuesta exitosa: el cliente descarta esos datos. La prueba simuló la lectura diferida; TypeScript y ESLint aprobaron. Cambio local posterior al PR #140.

A-008: al cambiar el token se limpia la revisión global anterior; volver a asignar el mismo token conserva la revisión. Las pruebas del servicio y AuthProvider, TypeScript y ESLint aprobaron. Cambio local posterior al PR #140.

A-008: una prueba adicional confirmó que la cabecera de revisión de una respuesta tardía de otra sesión no sobrescribe la revisión vigente. La prueba del servicio y ESLint aprobaron con respuestas simuladas.

A-008: el PR #140 se integró el 10-12-2026 mediante `8c69994` después de aprobar los siete controles obligatorios en `5356dd4`. La protección adicional de lectura diferida y aislamiento de revisión permanece en commits locales posteriores; la homologación en dos computadores sigue pendiente.

A-002: una consulta HTTPS posterior validó la cadena y negoció TLS 1.3; el certificado servido vence el 17-12-2026 a las 04:52:25 UTC, posterior al observado el 10-12. Esta observación acredita el certificado servido en ese momento, no la renovación futura ni la recuperación de MariaDB.

A-009/A-010: el 10-12-2026 los issues #127 y #64 seguían abiertos; el transporte `Idempotency-Key` y su retención no están acordados. Se corrigió el contrato de duplicación para reflejar el marcador local integrado en el PR #135 y sus límites entre cuentas y dispositivos, sin presentar esa conciliación como idempotencia del servidor.

A-001: el 12-12-2026 se corrigió la actualización del resumen financiero alternativo del dashboard cuando el servidor responde 404 al resumen agregado. Se detiene el sondeo del método no disponible y se actualiza el resumen por proyecto mientras la vista está activa. Playwright con API simulada verificó la actualización y su suspensión al salir; aprobaron la regresión completa, 80 pruebas Vitest, TypeScript y ESLint. La carga crece con los proyectos y falta medirla con datos reales autorizados.

A-008: el cliente descarta también el detalle de un error si la sesión cambia durante su lectura. Una prueba simuló un 403 diferido con detalle de la sesión anterior; TypeScript y ESLint aprobaron. Cambio local posterior al PR #141.

## A · Resumen alternativo del dashboard · 2026-12-12

En WebView2 nativo, con API sintética aislada y el agregado respondiendo 404, se observaron tres consultas de resumen por proyecto durante el intervalo de observación y ninguna después de cambiar de módulo. La primera comprobación con espera fija de 6,5 s falló por temporización; la observación ampliada confirmó la actualización. Evidencia privada: `C:\Users\basti\AppData\Local\SEFEL\A009-duplicacion-aislada\dashboard-fallback-native.png`. No acredita carga ni comportamiento de producción.

## Organización y backlog único · 2026-12-12

El propietario estableció un único responsable para frontend y backend. El tablero conserva 76 tareas y sus identificadores históricos (10 A y 66 B); había 15 completadas, 57 en validación y cuatro bloqueadas antes de este ajuste. B-018 deja de depender de otra persona y pasa a validación técnica: falta integrar y probar el contrato de aprobación de gastos. A-002 sigue sujeto a autorización para programar el respaldo comercial y definir retención y copia externa; B-003 y B-007 dependen de decisiones empresariales. Los registros anteriores mantienen su atribución original. Los estados históricos requieren cotejo contra main y pruebas actuales.

## B-018 · Revisión de gastos · 2026-12-12

El RPC de revisión no estaba expuesto y respondía 404. El candidato registra el método como escritura con If-Match y muestra estados y acciones de revisión en Proyectos; los permisos y las transiciones siguen validados por el servidor. Pasaron prueba HTTP en SQLite y prueba HTTP con MariaDB 11.4.14 aislada, además de seis ensayos de dominio y restauración en MariaDB. Playwright con API simulada verificó el rechazo desde la interfaz. La primera ejecución MariaDB comenzó antes de que el servicio local estuviera listo y falló con conexiones rechazadas; tras esperar, los seis casos aprobaron. Pendientes: pruebas nativas integradas, revisión de carga, compatibilidad de cliente-servidor y rollback de migración 009; sin despliegue comercial.

B-018: PR #144 integrado mediante `114c826` con las comprobaciones obligatorias aprobadas. La prueba de interfaz usó datos simulados; sigue pendiente la homologación nativa y comercial.

B-066: en `114c826` aprobaron 10 pruebas de importación del catálogo con MariaDB 11.4.14 local aislada, incluidas confirmaciones concurrentes y cambios de dependencias. La primera invocación no ejecutó casos por faltar openpyxl en el intérprete; se reutilizaron las dependencias locales fijadas del proyecto.

B-066 / #98: se preparó transporte HTTP autenticado para plantillas, vista previa y confirmación de Recursos, APU y Partidas, con tamaño máximo dedicado, huella de dependencias e If-Match. Aprobaron 52 pruebas de API y catálogo, incluidas MariaDB 11.4.14 aislada y revalidación de dependencias por HTTP; la regresión Playwright y el recorrido en WebView2 con API sintética verificaron vista previa y confirmación. La descarga nativa XLSX aprobó la validación de ruta Rust. La primera prueba nativa usó una compilación contaminada por una compilación simultánea; se reconstruyó por separado y el recorrido aprobó. Pendiente homologar con FastAPI y MariaDB reales desde el ejecutable, límite del proxy y despliegue. No se ha modificado producción.

B-001/B-002: 15 pruebas de identidad, asignación de proyectos, revocación y TOTP aprobaron en MariaDB 11.4.14 aislada sobre `86db551`; los casos TOTP puros no requieren MariaDB. La homologación comercial y la prueba física en dos equipos siguen pendientes.

A-010: candidato local agrega `Idempotency-Key` para gastos y compromisos, validación de capacidad autenticada y persistencia de la clave sin guardar datos financieros en el equipo. La repetición con la misma clave devuelve el ID anterior y sigue comprobando permisos; ante respuesta incierta conserva revisión manual, especialmente tras reinicio. La prueba HTTP sobre MariaDB aislada verificó reintento y revocación de alcance. La copia empresarial sanitizada no conserva claves: recuperar operaciones inciertas después de restaurarla exige conciliación manual. Sin despliegue.

A-010: la suite de 23 casos de concurrencia presupuestaria e idempotencia aprobó en MariaDB 11.4.14 aislada; la regresión Playwright verificó bloqueo del formulario y repetición con la misma clave. La capacidad se consulta con sesión autenticada y se comprueba la tabla requerida. El backend anterior se rechaza antes de enviar altas. WebView2 nativo con API sintética verificó que el reintento conserva la clave y bloquea la edición; evidencia privada `C:\Users\basti\AppData\Local\SEFEL\A009-duplicacion-aislada\financial-key-native.png`. Aprobaron 83 pruebas Vitest, TypeScript, ESLint y la regresión Playwright; la validación nativa usa API sintética. Pendiente CI y homologación comercial con dos equipos.

Requisito 02: candidato local conecta emisión administrativa y canje de códigos de recuperación con controles de rol, `If-Match`, caducidad, un solo uso, límite de intentos y revocación de sesiones. Aprobaron 31 pruebas API, recuperación y trabajadores con MariaDB aislada; Playwright comprobó emisión y canje con API sintética y WebView2 comprobó el canje con API sintética. La migración 013 y la homologación comercial continúan pendientes. No se ha desplegado.

B-008/B-021/B-026/B-036/B-040/B-041/B-044: en el candidato `e10987a` aprobaron 17 pruebas de integridad y restauración con MariaDB 11.4.14 aislada. Incluyen publicación y verificación de respaldo, dependencias y artefactos; no acreditan el respaldo periódico comercial ni recuperación fuera de la VPS.

B-023: aprobaron dos pruebas de revocación de sesiones y conservación de TOTP, y una inspección de disparadores y definidor con MariaDB aislada. El primer ensayo combinado tuvo un timeout de conexión durante la concurrencia; al repetirlo aisladamente, los tres casos aprobaron. No acredita recuperación comercial.

Requisito 02: se comprobó que un restablecimiento exitoso no elimina `locked_until`. Ese campo también representa bloqueos administrativos, por lo que limpiarlo automáticamente podría evadir una decisión de seguridad. Se conserva el control; un administrador debe desbloquear la cuenta cuando corresponda. Diferenciar causas de bloqueo requiere una evolución de esquema y pruebas específicas.

2026-12-12 — Organización: se corrigió la contradicción introducida tras la unificación del equipo; AGENTS, la especificación y el tablero identifican un único responsable y conservan los IDs y atribuciones históricas. El verificador de gobernanza comprueba la instrucción vigente. No se alteraron protecciones ni revisiones existentes.

2026-12-12 — H09: MariaDB aislada: 20 pruebas de revisiones aprobadas; escrituras externas intercaladas verificaron que cabecera, partidas y total conservan la misma instantánea que su revisión. Commit de prueba `3e13d5c`; PR #154 en CI. Pendiente homologación comercial en dos equipos.

2026-12-12 — PR #154 integrado en `7fe95a0` tras aprobar sus comprobaciones. La homologación comercial en dos equipos y el despliegue compatible siguen pendientes.

2026-12-12 — Trazabilidad: los requisitos 09, 17 y 18 ahora reflejan el cliente y API integrados; se distinguen las pruebas aisladas, la homologación pendiente y la decisión empresarial de traspaso a obra.

2026-12-13 — B-067: se reprodujo en MariaDB aislada que una columna `company.phone` ausente podía quedar reemplazada silenciosamente por el valor SQLite predeterminado. La copia lógica ahora rechaza columnas faltantes o desconocidas para esquema 6 y conserva el respaldo anterior. Aprobaron 10 pruebas de respaldo/rendimiento y los dos casos dirigidos de columnas. No acredita restauración comercial ni reemplaza un volcado nativo con disparadores.

2026-12-13 — Requisito 34: se inició un cálculo local de avance ponderado por costo directo contractual histórico, sin interpolar partidas sin avance ni generar porcentaje con costo total cero. Cuatro pruebas unitarias aprobadas. La persistencia, API, seguridad por proyecto, restauración, interfaz y homologación no están implementadas.

2026-12-13 — B-068: candidato local agrega mediciones históricas por partida, aislamiento por proyecto, control `If-Match`, ponderación explícita y formulario que preserva la edición ante cambios y exige revisar envíos inciertos. MariaDB aislada verificó migración 015, API, rechazo de revisiones obsoletas, respaldo, restauración, sanitización y rechazo de registros corruptos; las pruebas de interfaz usan API simulada. Falta homologación nativa y comercial, verificar recuperación de copias anteriores y validar la ponderación empresarial. No desplegado.

2026-12-13 — B-068: una copia sintética anterior a 015 se preparó con SHA-256 verificado, se restauró en MariaDB aislada y conservó el origen. Se rechazaron huella incorrecta, archivo de destino existente, WAL activo y otra tabla faltante. El procedimiento aún requiere prueba con un respaldo comercial real y autorización para actuar en producción.

2026-12-13 — B-068: TypeScript, ESLint y 101 pruebas Vitest aprobados; 48 pruebas combinadas de API, bitácora y respaldos, 27 de migración y avance y casos dirigidos adicionales aprobaron en MariaDB aislada. Playwright verificó el flujo de avance con API simulada. Sigue pendiente validación nativa y comercial.

2026-12-13 — B-068: compilación Tauri de staging y WebView2 nativo verificaron inicio, consulta y registro de avance con FastAPI y MariaDB aisladas, junto con su observación. Se corrigió y verificó el formato decimal con coma. Captura sintética privada: `C:\Users\basti\AppData\Local\SEFEL\Avance-fisico-080a5501cf\avance-nativo.png`. El servicio temporal quedó detenido. Esta prueba no acredita dos equipos ni operación comercial.

2026-12-13 — B-068: la reconciliación de envíos inciertos consulta ahora historial paginado autorizado, sin exponer cuentas ni importes. Las pruebas cubren permisos, dos sesiones API sobre MariaDB y la revisión de historial con interfaz simulada. El ensayo anterior de disparadores falló por lentitud en una instancia local con 1.193 esquemas sintéticos; en otra instancia MariaDB aislada limpia aprobaron cinco casos.

2026-12-13 — B-068: historial y fecha local verificados en WebView2 nativo con FastAPI y MariaDB aislada; captura privada actualizada. Se verificó que una falla de consulta impide confirmar la revisión de un envío incierto. La primera suite completa tuvo 371 casos aprobados y una migración rechazada por reutilizar un destino sintético ocupado; se inició nuevamente contra un destino vacío.

2026-12-13 — Organización: el PR #157 propone reintroducir responsables técnicos separados y revisión cruzada; contradice la instrucción posterior del propietario que establece un responsable único. No se ha integrado ni modificado el PR; se preserva su contribución para aclaración.

2026-12-13 — B-068: validación adicional de entradas y prueba que bloquea la confirmación cuando falla el historial. El método de ponderación sigue sujeto a aceptación empresarial.

2026-12-13 — B-068: suite completa de backend aprobó 372 pruebas con MariaDB 11.4.14 aislada y destino nuevo; se excluyen los tres métodos GUI conforme a `backend/tools/run_tests.py`. TypeScript, ESLint y pruebas dirigidas de interfaz aprobaron en el candidato; pendiente CI, decisión empresarial sobre ponderación y homologación comercial.

2026-12-13 — B-068: auditoría de copias en modo lectura identifica también avances corruptos sin modificar el archivo. Aprobaron nueve pruebas del auditor y la restauración negativa en MariaDB aislada.

2026-12-13 — B-068: el formulario conserva la revisión observada al comenzar la edición. Si cambia antes de guardar, impide el envío y solicita revisar nuevamente; la revisión global también detecta cambios ajenos a la partida, por diseño conservador. La prueba de interfaz confirmó que no se envía una edición obsoleta.

2026-12-13 — B-068: las consultas activas de avance e historial se actualizan cada cinco segundos y al recuperar foco o conexión; una prueba de interfaz observó la actualización y conservó el formulario en edición. No se atribuye sincronización inmediata ni se sustituye el control de revisión.

2026-12-13 — B-068: el verificador de restauración nativa reconoció en MariaDB 11.4 aislada los disparadores instalados desde la migración 015 con definidor y permisos comprobados. La prueba no sustituye una restauración comercial.

2026-12-13 — Requisito 44: candidato local consulta mediante API autorizada, restringe proyectos a asignaciones vigentes, excluye presupuestos y contactos para Terreno y limita resultados. Ensayos SQLite y MariaDB aislada, permisos e inyección literal aprobados; pruebas de interfaz simulada cubren Ctrl+K, resultados, contactos y errores. Pendiente homologación nativa e integración.

2026-12-13 — B-069: Tauri/WebView2 nativo con FastAPI y MariaDB 11.4 aisladas verificó Ctrl+K, búsqueda y navegación al catálogo filtrado. Captura sintética privada en `C:\Users\basti\AppData\Local\SEFEL\Busqueda-fisico-76c02cdfcc\busqueda-nativa.png`. Playwright, 112 pruebas Vitest, TypeScript y ESLint aprobaron; la API y alcance aprobaron 33 pruebas en conjunto aislado. Pendiente CI y homologación comercial.

2026-12-13 — B-069: al navegar desde búsqueda se restablecen filtros de categoría y estado del módulo destino para no ocultar el resultado; TypeScript y 24 pruebas dirigidas de H09 y búsqueda aprobaron.
2026-12-15 — Integración local de correcciones de navegación y presupuestos: `9c76afb`, `36a06ef`, `c2f3cc5` y `7b683c1`. La asociación adicional conserva el presupuesto financiero base y no modifica documentos emitidos. Cinco pruebas de dominio SQLite y una comprobación independiente con MariaDB 11.4 aislada verificaron asociación, idempotencia, costos, PDF y restauración; la validación de concurrencia y permisos en producción sigue pendiente. El servidor comercial anterior no devuelve la revisión del total, por lo que el cliente bloquea escrituras de borradores para proteger H09. El candidato no está desplegado: la revisión automática rechazó por política iniciar el backend aislado en la VPS, sin motivo más específico. La copia restaurada de producción contenía 24 tablas y 10 disparadores, y las migraciones 003–015 se ensayaron en esa copia; aún faltan comprobación funcional de disparadores, migración 016 y reversión. La creación de proyectos independientes y selección de proyecto desde el formulario de presupuesto continúan pendientes. No se modifica la cuenta propietaria.
2026-12-15 — Asociación adicional: cinco pruebas de dominio y una de API verifican controles de revisión, permisos, idempotencia y preservación de costos y PDF. Un ensayo independiente en MariaDB 11.4 aislada verificó migración, asociación y restauración. Frontend: 129 pruebas aprobadas, TypeScript y ESLint aprobados. Se compiló el instalador local del código `7b683c1`; no se instaló ni homologó contra el backend comercial, que sigue informando `1.8.0-rc5`. Permanece pendiente el proyecto creado antes de su primer presupuesto y la verificación final de VPS.
2026-12-15 — `a836c7f` permite seleccionar un proyecto existente al crear un presupuesto adicional; no modifica el presupuesto base. Si falla la asociación después de crear el borrador, informa que ya existe para evitar duplicarlo. La consulta de asociaciones activas se actualiza cada cinco segundos. La suite de interfaz aprobó 132 pruebas antes del último ajuste de invalidación; después, 21 pruebas dirigidas H09 y asociación aprobaron. El instalador candidato compiló con ese código, pero no está instalado ni verificado contra producción. La creación de proyectos sin presupuesto previo aún no está implementada.
2026-12-15 — El código de cliente `a836c7f` compiló el instalador candidato local. Aprobaron 132 pruebas frontend. Un ensayo adicional contra una instancia MariaDB 11.4 temporal verificó dos asociaciones concurrentes idempotentes, una sola relación persistida, costos y PDF históricos sin cambios y recuperación del vínculo desde respaldo. La validación nativa y el despliegue del backend comercial continúan pendientes.
2026-12-15 — La comprobación funcional de la restauración comercial aislada detectó error MariaDB 1142: el DEFINER `sefel_comercial_trg@localhost` existe, pero no tiene permiso TRIGGER sobre la copia restaurada. No se acredita restauración recuperable ni protección funcional en esa copia; se requiere resolver permisos específicos del esquema aislado, repetir operaciones de disparadores y verificar limpieza de privilegios. No se modificaron los permisos comerciales. La aplicación del candidato en VPS permanece bloqueada por rechazo automático de política.
2026-12-15 — En la copia aislada comercial se reprodujo el error 1142 del DEFINER. Con permisos SELECT y TRIGGER concedidos temporalmente solo sobre esa copia, las operaciones contra un presupuesto emitido y un PDF histórico fueron rechazadas por sus disparadores con el error esperado 1644. Se revocaron los permisos temporales y se comprobó que no quedaran privilegios de esquema. No se alteraron privilegios de producción. La copia vuelve a requerir permisos antes de usarse; quedan pendientes restauración integral y runbook de DEFINER.
2026-12-14 — Cotejo de la prueba mencionada como «19 usuarios»: el archivo privado `%USERPROFILE%/Documents/Codex/Evaluacion-IV-SEFEL/umbral.json` registra ráfagas de consultas `resources` desde un único cliente HTTP y una sola sesión, no 19 personas ni 19 sesiones independientes. Con 19 solicitudes concurrentes hubo 95 respuestas 200 de 95 y p95 de 962,64 ms para las respuestas exitosas; con 20 hubo 95 respuestas 200 y cinco 503 de 100. No se registraron duración total, solicitudes por segundo, CPU ni memoria en ese archivo; por tanto no demuestra capacidad en usuarios ni un límite comercial. Fecha registrada: 2026-12-14 23:45:55, entorno local aislado.
2026-12-15 — Comparación de solo lectura entre el esquema comercial y la copia aislada reciente: coincidieron cuenta propietaria, material de contraseña, perfil y RUT, sin mostrar sus valores. No se comparó el estado TOTP. Una prueba de API con MariaDB local aislada verificó que `budget`, `lines` y `total` devuelven la misma revisión, que una edición vigente responde 200 y que una escritura obsoleta responde 409; no acredita el binario de la VPS. Frontend: 134 pruebas aprobadas en el código anterior a los últimos cambios de navegación, con las pruebas dirigidas posteriores aprobadas.
2026-12-16 — En MariaDB 11.4 temporal aislada aprobaron 16 pruebas de migración y restauración de artefactos y presupuestos emitidos. El ensayo separado recuperó un snapshot histórico sin modificar sus bytes, preservó PDF, y comprobó proyectos sin presupuesto, asignación, asociaciones concurrentes y restauración. No sustituye la homologación de la copia comercial ni valida el candidato en la VPS.

2026-12-16 — Sobre `f1f5d77`, Vitest aprobó 140 pruebas y ESLint no informó errores. Se compiló un candidato NSIS comercial local con origen HTTPS configurado; no se instaló ni homologó. El backend comercial sigue incompatible con las revisiones requeridas y su actualización permanece bloqueada por la revisión automática de política; no se ha indicado una razón específica. La compilación no acredita edición ni asociación contra producción.

2026-12-16 — `24743f8` protege la creación de presupuestos frente a una respuesta incierta: conserva un marcador por cuenta y servidor, bloquea el reenvío y solicita comprobar los registros antes de intentarlo nuevamente. Una prueba reproduce la interrupción y la reapertura de la pantalla. Vitest aprobó 141 pruebas y ESLint no informó errores. Falta homologación nativa y del backend comercial compatible.

2026-12-16 — Dos pruebas adicionales verifican que una caída al consultar la lista impide el envío y que un rechazo HTTP 422 permite corregir y reintentar sin bloquear la creación. Vitest aprobó 143 pruebas. Estas comprobaciones son simuladas; no sustituyen la validación nativa ni la actualización comercial.

2026-12-16 — Ejecutable de staging compilado desde `30baa10`, WebView2 con FastAPI y MariaDB 11.4 en loopback y datos sintéticos: Cargo Mayor inició sesión, cambió una cubicación de 2,5 a 3 y observó el recálculo de $55.000 a $66.000; creó un proyecto sin presupuesto, creó un presupuesto para ese proyecto y comprobó la asociación como base y la navegación al proyecto. El control financiero permaneció bloqueado para el presupuesto en elaboración. No se probó producción ni se acredita aún sincronización entre equipos. En esta navegación se detectó y corrigió un mensaje antiguo que afirmaba que solo se podían crear proyectos desde presupuestos emitidos.

2026-12-16 — La homologación nativa reveló que asociar un presupuesto adicional fallaba si el presupuesto base estaba en elaboración. Se ajustó la validación para permitir el vínculo informativo cuando hay base, sin habilitar gastos ni cambios financieros; se conserva el rechazo para proyectos finalizados o sin presupuesto base. Dieciséis pruebas de dominio y API aprobaron en SQLite. Se reinició solo FastAPI aislada y WebView2 con MariaDB 11.4 confirmó la asociación de PRE-000001 manteniendo el presupuesto base #2. Pendiente el despliegue comercial y pruebas de clientes independientes.

2026-12-16 — El menú se ordenó según el recorrido Contactos → Recursos → APU → Partidas → Presupuestos → Proyectos, manteniendo rutas y permisos. La suite frontend aprobó 143 pruebas; falta verificar el orden en la siguiente compilación nativa.

2026-12-16 — Se compiló el instalador comercial candidato desde `14ba7cb`, sin instalarlo ni desplegar el backend. La suite backend, ejecutada con el entorno de dependencias fijadas del proyecto, terminó con 428 pruebas y 166 omisiones; no acredita las pruebas omitidas. Una ejecución previa con el Python global falló por `openpyxl` ausente y `pypdf` incompatible; se repitió con las dependencias correctas. La homologación nativa anterior utilizó MariaDB y datos sintéticos aislados.

2026-12-16 — Dos clientes Tauri nativos en el mismo Windows, con perfiles WebView2 independientes y cuentas Cargo Mayor y Jefe de Terreno, consultaron el mismo entorno FastAPI/MariaDB aislado. Cargo Mayor cambió el acero sintético de $2.000 a $2.100; en Terreno se observó el valor nuevo en la primera consulta visual, 166 ms después de recuperar el foco. No se midió el tiempo desde el guardado ni se acreditó sincronización entre computadores físicos. Se añadió recarga manual compartida a recursos, contactos, partidas, APU, presupuestos y proyectos; conserva formularios y comunica errores. Vitest aprobó 145 pruebas, ESLint y TypeScript aprobaron.

2026-12-16 — Se compiló un instalador candidato desde `ee54ea5`, sin instalar ni homologar en producción. La consulta HTTPS de solo lectura a `/health` respondió HTTP 200, con certificado verificado y versión informada `1.8.0-rc5`; este dato no identifica por sí solo el commit desplegado ni acredita compatibilidad. Se detuvieron FastAPI y MariaDB locales de la homologación aislada.

2026-12-16 — Recursos, contactos, partidas y APU agrupan registros activos antes de inactivos y ordenan cada grupo por identificador descendente. La API no entrega fecha de creación para estos catálogos: el identificador es una aproximación, no una marca temporal acreditada. Vitest aprobó 146 pruebas y también aprobaron ESLint y TypeScript; falta homologación nativa del cambio.

Durante el apagado, una interpolación incorrecta expuso una credencial de la instancia MariaDB local sintética en la salida de una herramienta. La instancia escuchaba solo en loopback y fue detenida; no se trataba de una credencial comercial. Antes de reutilizar esa instancia, rotar su contraseña y actualizar sus configuraciones privadas de prueba sin publicar valores.

2026-12-16 — Los selectores de nuevas asociaciones excluyen recursos, APU y partidas inactivos; los registros históricos no se modifican y la validación del servidor permanece vigente. Vitest aprobó 147 pruebas; ESLint y TypeScript aprobaron. Falta comprobar los selectores en el ejecutable nativo y desplegar la versión compatible.

2026-12-16 — Se corrigió el encabezado y el texto alternativo ante HTTP 401: el rechazo también puede deberse al segundo factor o bloqueo, por lo que ya no se atribuye automáticamente a contraseña incorrecta. Se conserva el detalle seguro devuelto por la API. Vitest aprobó 147 pruebas; ESLint y TypeScript aprobaron. La API actual no devuelve intentos restantes, por lo que la interfaz no puede mostrar una cifra real; requiere definir y validar un contrato que no permita enumeración de cuentas.

2026-12-16 — La prueba HTTP de asociación con presupuesto base en elaboración comprueba rechazo 409 de una revisión obsoleta, ausencia de escritura en el rechazo, asociación posterior, conservación de costos y mantenimiento de la base. Aprobaron tres pruebas API con SQLite y dependencias fijadas. Esta prueba complementa la observación nativa con MariaDB aislada; no acredita producción.

2026-12-16 — La regresión Playwright detectó controles inaccesibles fuera del área visible en avance físico y bitácora del diálogo financiero. Se agregó desplazamiento al contenido de ambas pestañas. La repetición completó 39 escenarios observados, incluidos avance y revisión de bitácora, con salida cero. Se ejecutó en navegador con API simulada, no acredita WebView2 ni producción.

2026-12-16 — Se compiló el candidato Windows desde `b97c0b8` después de corregir el desplazamiento. Vitest aprobó 147 pruebas; ESLint y TypeScript aprobaron. El instalador no tiene firma Authenticode y no fue instalado ni homologado contra producción. La rama local continúa pendiente de integración y el backend comercial de actualización.

2026-12-16 — Sobre `965b29e` se ejecutaron conjuntamente los módulos locales de TOTP administrativo, trabajadores, vínculos de presupuestos y reglas académicas: 53 pruebas, 13 omitidas, resultado OK. Esta ejecución no acredita las omitidas ni sustituye la homologación comercial con MariaDB.

2026-12-16 — Las 13 pruebas omitidas de trabajadores se ejecutaron posteriormente en una instancia MariaDB 11.4 nueva, sintética y ligada a loopback: 13 aprobadas. La instancia temporal se detuvo al finalizar. No se reutilizó la credencial local expuesta y no se intervino la VPS comercial.

2026-12-16 — La ejecución aislada de migración, comprobación de restauración nativa y concurrencia reunió 31 pruebas: 30 aprobaron y una falló inicialmente porque faltaba el esquema sintético de destino. Tras crearlo vacío, la prueba de migración, respaldo e inmutabilidad se repitió y aprobó. MariaDB quedó detenida. No equivale a restaurar ni validar el respaldo comercial.

2026-12-16 — Inspección del NSIS generado para `b97c0b8`: incluye `WebView2Loader.dll`, comprueba WebView2 y utiliza el instalador bootstrapper descargado cuando falta; conserva el nombre SEFEL y la identidad `cl.sefel.desktop`. El ejecutable no está firmado. La inspección del script no sustituye una instalación limpia o actualización en otro Windows.

2026-12-16 — Se ejecutaron 27 pruebas de precisión de precios y concurrencia con configuración MariaDB 11.4 aislada: resultado OK. Las trazas de fallos de PDF corresponden a fallos de almacenamiento simulados por la suite. La instancia temporal se detuvo; esta ejecución no acredita dos clientes nativos ni producción.

2026-12-16 — `cargo test --target x86_64-pc-windows-gnu` aprobó 12 pruebas Rust en tres suites sobre el cliente actual. No sustituye la homologación del instalador ni del backend comercial.

2026-12-16 — El registro original identifica el rechazo del 15 de diciembre como `call_2d8f3918848f44f8a2c9f8448c757cdf`: la creación del proceso de un comando SSH que preparaba un candidato en el puerto interno 18891 fue rechazada con `blocked by policy`. La herramienta no dio más motivo. No repetir la operación ni trasladarla a otra vía para eludir el rechazo; pendiente aclaración del procedimiento permitido. El proxy comercial apuntaba a 127.0.0.1:8769 y el usuario informó que pertenecía al proceso 9440, versión en ruta `Comercial-31e8705`; datos observados en esa sesión, sujetos a reconfirmación.

2026-12-16 — Backend empaquetado desde `33d3614` con dependencias Python fijadas: iniciado en loopback con MariaDB 11.4 y esquema sintético independiente. `/health`, inicio de sesión de Cargo Mayor y consulta de un presupuesto respondieron correctamente. Se detuvieron ambos servicios de ensayo. No se probó el paquete contra la VPS, migraciones comerciales ni TOTP del propietario.

2026-12-16 — Inventario de archivos rastreados modificados en los worktrees registrados: la carpeta principal contiene cuatro cambios de backend ya resguardados con coincidencia de hashes; `SEFEL-a-homologacion-local` contiene tres cambios de configuración de staging, respaldados además en `AppData/Local/SEFEL/resguardo-homologacion-20261216.patch`. La consulta no cubrió archivos no rastreados ni clones independientes; no se eliminó ningún worktree.

2026-12-16 — Inventario complementario de archivos no rastreados en los worktrees registrados: `login-intentos/SEFEL/backend/src/test_login_privacy.py` contiene pruebas de privacidad y bloqueo de acceso que requieren revisión antes de decidir su integración; tres copias contienen resultados locales de Vitest y `Preflight-B001-638b3cd434764138bad4dcfcf5b2ad71` contiene tres archivos `.stage-*.md`. Se conservaron todos; no se inspeccionaron clones independientes ni archivos excluidos por Git.

2026-12-16 — El paquete privado de revisión incorpora un archivo generado desde `33d3614` con 26 documentos, esquemas y migraciones, incluidas 016 y 017, y el procedimiento de restauración. El manifiesto incluye los SHA-256 del instalador, backend, documentación y advertencias. La revisión de nombres no encontró archivos de entorno, bases, credenciales ni respaldos; no constituye escaneo exhaustivo de contenido. No se ejecutaron migraciones ni se modificó producción. Antes de utilizarlas es necesario cotejar el esquema activo y ensayar restauración y reversión.

2026-12-16 — En MariaDB 11.4 sintética y aislada se inició el backend empaquetado de `33d3614`, se autenticó Cargo Mayor y se creó y editó la cabecera de un presupuesto mediante la API con las revisiones global y específica; la lectura posterior confirmó la modificación. Una primera ejecución se detuvo antes de escribir por tratar como sensible a mayúsculas el nombre de una cabecera; se corrigió el cliente del ensayo. Se detuvieron ambos procesos y se comprobó que los puertos de ensayo quedaron libres. No acredita partidas, cliente nativo, migraciones comerciales ni VPS.

2026-12-16 — Sobre el backend empaquetado `33d3614` y MariaDB sintética aislada se creó un presupuesto y se agregó, modificó y eliminó una partida: se verificaron totales de 55.000 y 66.000, rechazo HTTP 409 de revisión obsoleta, emisión, rechazo de edición del emitido y recuperación repetida de los mismos bytes PDF (SHA-256 `2ee3aff132368fe4f20e786a50594f40fe02872166ee26a60114b815eb08ab50`). El primer ensayo llegó a emisión y obtuvo 422 porque omitió el cliente requerido; se repitió con un cliente sintético y aprobó. No acredita cambios posteriores de precios maestros, cliente nativo ni producción. Se detuvieron los procesos aislados.

2026-12-16 — Con el mismo paquete y MariaDB sintética se emitió un presupuesto de 55.000, se cambió el precio maestro del acero y se verificó que el total emitido y el PDF recuperado conservaron exactamente sus bytes (SHA-256 `382d9713e8b38c520b85cafb4cbc971492af56b1e191fbe51dc7dfe3cdd32fbb`). No se midió el nuevo costo unitario ni se realizaron comprobaciones en producción. Los procesos de ensayo se detuvieron.

2026-12-16 — Ensayo económico complementario del backend empaquetado con MariaDB sintética: acero a 2.000, costo unitario 22.000, cantidad 2,5 y presupuesto emitido 55.000; tras cambiar el acero a 3.000, el costo unitario pasó a 27.000 y el presupuesto emitido conservó 55.000 y los mismos bytes PDF (SHA-256 `f4f797ddaf0469b915c01c309b40f33d7f75f9aedd018dbcf2ff0c2dd5bd2c55`). La comprobación fue por API local, no acredita EXE ni producción. Se detuvieron los servicios aislados.

2026-12-16 — En el backend empaquetado `33d3614` y MariaDB sintética se crearon dos proyectos y dos presupuestos: se asignó el presupuesto base, se vinculó el adicional sin efecto financiero, se verificaron ambos vínculos por API y se rechazó con HTTP 422 la asignación del adicional a otro proyecto. No acredita la interfaz nativa, migración de datos comerciales ni VPS. Procesos de ensayo detenidos.

2026-12-16 — En el backend empaquetado y MariaDB sintética se autenticaron Administrador, Cargo Mayor y Jefe de Terreno y aprobaron diez comprobaciones de acceso por API: trabajadores, recursos y presupuestos según perfil, y rechazo de consultas financieras de Terreno con un identificador de proyecto inexistente/no asignado. No demuestra aislamiento frente a un proyecto existente no asignado, ni valida propietario, TOTP, interfaz o producción. Se detuvieron los servicios aislados.

2026-12-16 — Ensayo adicional sobre backend empaquetado y MariaDB sintética: Cargo Mayor creó y consultó un proyecto existente no asignado a Terreno. El proyecto no apareció en el listado de Terreno y cinco consultas directas de costos, gastos, compromisos, bitácora y avance devolvieron HTTP 403. No acredita la operación sobre un proyecto asignado, documentos, propietario, TOTP ni cliente nativo. Se detuvieron los procesos aislados.

2026-12-16 — Al ensayar adjuntos contra el backend empaquetado `33d3614`, un PNG con suma de comprobación inválida provocó HTTP 500 por `SyntaxError` de Pillow. Se corrigió el validador para responder como entrada inválida y se agregó regresión tanto del validador como del transporte HTTP (422). Pasaron cuatro pruebas específicas y la suite de adjuntos con 10 aprobadas y 12 omitidas por ausencia de MariaDB configurada. El candidato empaquetado anterior todavía contiene el defecto; requiere recompilación y homologación antes de despliegue. No se modificó producción.

2026-12-16 — La suite de adjuntos con MariaDB sintética ejecutó 22 pruebas: 21 aprobaron y una falló por timeout de conexión; al repetir únicamente la fallida con la misma instancia, pasó. No se acredita una ejecución completa sin fallos. Al inspeccionar el registro se descubrió que la configuración previa de MariaDB de ensayo escuchaba en todas las interfaces, a pesar de afirmaciones anteriores de aislamiento por loopback: la instancia sintética está detenida y las credenciales eran exclusivas de ensayo. La repetición se inició explícitamente con `--bind-address=127.0.0.1`. Antes de otros ensayos, verificar el enlace efectivo y usar credenciales restringidas; no reutilizar esta configuración como prueba de aislamiento anterior.

2026-12-16 — Backend recompilado desde `a09414f` con corrección de PNG corrupto, empaquetado para revisión privada (SHA-256 `d8c9a083b426e07a2649fea94b5b457677a7324b0ed453a95888a93472f68068`). Con MariaDB sintética y enlace explícito a loopback: PNG corrupto HTTP 422, adjunto válido recuperado con bytes y SHA-256 correctos, y listado/descarga de proyecto ajeno HTTP 403. Procesos detenidos. El paquete aún requiere homologación completa, restauración comercial y compatibilidad del cliente; el instalador no se modificó.

2026-12-16 — Inventario del registro Windows: SEFEL, SEFEL Presentación y SEFEL Staging aparecen como instalaciones distintas; se conservaron mientras no se homologue la actualización. SEFEL instalado declara versión 2.0.0 en `C:\Program Files\SEFEL`; una inspección estática de cadenas encontró la dirección pública comercial y no encontró el dominio de ejemplo ni las dos variantes localhost comprobadas, lo que no prueba el destino efectivo. La configuración fuente conserva nombre SEFEL, identificador `cl.sefel.desktop` e instalación por máquina, iguales a main; el instalador candidato no está firmado. La comprobación de actualización real sigue pendiente.

2026-12-16 — Se repitió íntegra la suite `test_receipts` con MariaDB 11.4 sintética, verificando antes que escuchaba exclusivamente en `127.0.0.1`: 22 pruebas aprobadas, sin omisiones. La instancia se detuvo después. Esto resuelve el timeout aislado previo de esa suite; no acredita recuperación de datos comerciales ni despliegue.

2026-12-16 — La compilación comercial de Tauri se realiza mediante `desktop/tools/build-production.ps1`, que exige un origen HTTPS explícito y configura conjuntamente URL, CSP y permisos HTTP. El ejecutable encontrado en `Target-Homologacion-A` contiene estáticamente la dirección comercial y no las variantes localhost ni el dominio de ejemplo comprobados (SHA-256 `1e16764af5e6bab9fac8faafb1e2c86a585cb5299bd461237920a7b821cccbfc`); no se ha acreditado que sea el ejecutable del instalador candidato ni su conexión efectiva. El código genérico mantiene un dominio de ejemplo y no debe empaquetarse como comercial sin el procedimiento de compilación previsto.

2026-12-16 — Se inspeccionó el NSIS candidato sin instalarlo y se extrajo temporalmente su `sefel.exe`: SHA-256 `a916a69ddea0808f2a689e524651e33c82cb27104aa701b12d4e958bc81b3cb9`. Contiene la dirección comercial y no contiene las variantes localhost ni el dominio de ejemplo buscados; el paquete también enumera `WebView2Loader.dll`. La presencia de cadenas no demuestra la conexión real, compatibilidad ni actualización; el ejecutable extraído se eliminó de la carpeta temporal y no se alteró la instalación.

2026-12-16 — Comprobación externa de solo lectura: `https://205.234.243.43/health` respondió HTTP 200 con `1.8.0-rc5` y validación TLS correcta; una conexión independiente negoció TLS 1.3 y mostró un certificado de Let's Encrypt con vencimiento local el 20-12-2026 a las 08:32:33. Verificar la renovación automática antes del vencimiento; la etiqueta de versión no identifica por sí sola el commit desplegado ni acredita la autenticación o edición comercial.

2026-12-16 — D-01 sobre backend empaquetado `a09414f` y MariaDB sintética enlazada a loopback: precio `0,0049`, consumo y factor `1,000001`, cantidad 100; costo unitario exacto `0,0049000098000049` y subtotal `0,49` confirmados por API y en el texto del PDF emitido. No acredita CSV ni visualización del ejecutable nativo. Procesos aislados detenidos.

2026-12-16 — Con el backend empaquetado `a09414f` y MariaDB sintética en loopback se abrieron dos sesiones independientes de la misma cuenta: ambas leyeron un presupuesto, la primera guardó cambios y la segunda recibió HTTP 409 al guardar con la revisión anterior; la lectura confirmó el cambio conservado. Tras cerrar la primera sesión, esta recibió 401 y la segunda siguió activa. Ensayo por API: no acredita conservación del formulario ni dos clientes nativos. Procesos detenidos.

2026-12-17 — A: recuperadas de login-intentos tres regresiones locales de privacidad, bloqueo tras reinicio y limitación del segundo factor. Las tres aprobaron sobre SQLite aislada. No se cambió el comportamiento ni se acreditó el contador solicitado; coordinación en #187. Rama fix/entrega-local-21d, base 6124b30.

2026-12-17 — A: MariaDB 11.4.14 sintética en 127.0.0.1: reproducido error 1142 de un definidor bloqueado sin privilegios; concedidos SELECT y TRIGGER por tabla únicamente en el esquema efímero, el borrador se editó y el emitido rechazó cambios. Sin cambios de privilegios comerciales. 	est_native_restore_check pasó; no demuestra recuperación del respaldo comercial.

2026-12-17 — A: al registrar una referencia externa, la confirmación ya distingue guardado exitoso de fallo al actualizar el historial; una excepción de lectura posterior no se interpreta como resultado de escritura incierto. Seis pruebas del componente, ESLint y TypeScript aprobaron. Sin cambio de contrato ni esquema.

2026-12-17 — A: tras reinicio de la VPS, el proxy respondió 502 y la tarea comercial terminó con código 1 mientras MariaDB aún no escuchaba en loopback. El propietario inició la tarea existente una vez; HTTPS volvió a responder. Se preparó wait-for-mariadb.ps1 en esta rama: espera el puerto de loopback antes de lanzar el ejecutable indicado, sin modificar la tarea ni credenciales. Dos pruebas sintéticas aprobaron. Pendiente revisión, despliegue autorizado, comprobación de argumentos y reinicio real; la causa exacta del código 1 no está demostrada.

2026-12-17 — A, requisito 51: rama feat/ayuda-contextual desde 7df8797. Ayuda accesible por módulo y guía integrada al cliente, sin servicio externo; prueba de apertura, consulta y cierre con API de interfaz simulada. Pendientes contraste en ambos temas, teclado y WebView2 nativo, y ampliar el manual según flujos reales antes de declarar el requisito completo.

2026-12-17 — A: la guía integrada incorpora pasos por módulo y secciones para los cuatro perfiles del requisito 85. Vitest dirigido, TypeScript y ESLint aprobados. Sigue pendiente comprobar el contenido completo y la interacción nativa en WebView2; no se declara homologación.

2026-12-17 — A: sobre main 86fbfad se verificó la suite del cliente (152 pruebas), TypeScript y ESLint. La ayuda incorpora cierre con Escape y retorno de foco probado en jsdom; sigue pendiente la validación visual y nativa.

2026-12-17 — A: ayuda y manual también accesibles desde la pantalla de ingreso. Tres pruebas dirigidas, TypeScript y ESLint aprobados; validación visual y WebView2 pendientes.
2026-12-17 — A: incidencia #124, rama fix/restablecer-conexion-124 desde 45fc412. Restablecer comprueba la dirección predeterminada sin volver a guardar la preferencia y queda deshabilitado durante una comprobación. Prueba de interfaz con almacenamiento y transporte simulados: cambio personalizado, prueba, restablecimiento y nueva apertura; TypeScript sin errores. Pendiente CI, revisión cruzada y validación nativa; no modifica el servidor ni producción.
2026-12-17 — A: suite completa Vitest de la rama fix/restablecer-conexion-124: 28 archivos y 152 pruebas aprobados; ESLint de ambos archivos modificados y TypeScript aprobados. Ensayo jsdom, no sustituye WebView2 ni CI.

2026-12-17 — A: PR #192, auditoría visual detectó una consulta de resumen tras abandonar Dashboard durante la transición. El panel detiene el sondeo al iniciar su salida. TypeScript, ESLint, 152 pruebas Vitest y auditoría completa Chrome con API simulada aprobaron localmente. Pendiente CI del nuevo commit y validación nativa.

2026-12-18 — A: en la rama feat/ayuda-contextual, sobre main da17bfd, la compilación nativa de prueba sin instalador terminó con éxito; aprobaron 155 pruebas Vitest, TypeScript y ESLint. La ayuda usa fondo opaco corregido en c7796fd. La compilación no acredita su funcionamiento en WebView2 ni la compatibilidad con el backend comercial; la rama sigue sin integrar. La regresión de #124 pasó con almacenamiento y transporte simulados; su validación nativa continúa pendiente.
2026-12-18 — A: la regresión visual del cliente en feat/ayuda-contextual (c9d451a) terminó con código 0 mediante npm run test:regression, usando Chrome sin interfaz y API simulada. Compila la interfaz y verifica los flujos cubiertos por desktop/tests/regression/audit.cjs; no sustituye la comprobación de ayuda en WebView2 ni la homologación con el backend comercial.
2026-12-18 — A/B: requisito 25, rama feat/eliminar-borrador desde ce8c84e. El servidor elimina solo borradores sin partidas, proyecto, documento o historial vinculado; protege emitidos y PDF y exige permiso comercial y revisión global. Interfaz obtiene datos y revisión antes de pedir confirmación. SQLite y MariaDB aislada: seis pruebas, más permisos y revisión obsoleta por RPC. Pendientes regresión completa, CI, anulación auditada y homologación; no se alteraron datos reales.
2026-12-18 — A/B: requisito 08 en feat/eliminacion-catalogo, desde ce8c84e. Implementación local de eliminación de recursos y partidas sin dependencias y desactivación cuando la base rechaza el borrado por integridad; pruebas SQLite y RPC de permisos y revisión obsoleta aprobadas. Pendientes interfaz, ensayos MariaDB, concurrencia y revisión integral; sin cambios en producción.
2026-12-18 — A/B: requisito 08, rama feat/eliminacion-catalogo. Recursos, partidas y APU ofrecen confirmación: el servidor comprueba dependencias y la base conserva sus restricciones; elimina los que carecen de referencias y desactiva los referenciados. SQLite y MariaDB 11.4.14 aislada: diez pruebas (una omisión específica de SQLite en MariaDB), incluyendo preservación de importes y PDF. API: permiso y revisión obsoleta verificados; cliente: 158 pruebas, TypeScript, ESLint y regresión visual local con API simulada. Pendiente CI, revisión de otros tipos de registro y homologación; sin operación sobre datos reales.
2026-12-18 — A/B: se detectó que las fotografías históricas de partidas pueden conservar referencias aun después de desasociar recursos y APU. La eliminación comprueba esas fotografías; ante identidad incompleta conserva e inactiva. Las fotografías antiguas no identifican el APU de manera estable, por lo que se conserva de forma conservadora si existen líneas históricas. SQLite y MariaDB 11.4.14 aislada: 14 casos, uno omitido por ser exclusivo de SQLite; se verificaron referencias desasociadas, identidad incierta y PDF íntegro. Quedan CI y homologación.
2026-12-18 — A/B: la verificación de referencias históricas consulta las líneas en lotes de 128; se probó una referencia después del primer lote. SQLite y MariaDB 11.4.14 aislada: 16 casos, uno omitido por ser exclusivo de SQLite. Compilación nativa de prueba sin instalador finalizada; la interacción de eliminación en WebView2 sigue pendiente. No se cambió producción.
2026-12-18 — A/B: el ensayo MariaDB aislado con dos instancias API y una revisión compartida ejecutó simultáneamente la asociación de un recurso a un APU y su eliminación: una petición fue aceptada y la otra recibió 409; las referencias no quedaron huérfanas. El ensayo y su entorno son sintéticos; no acredita dos computadores físicos.
2026-12-18 — A/B: requisito 25, eliminación de borrador sin dependencias integrada localmente con catálogo seguro desde main 97fd76f. Cliente captura la revisión global y muestra el presupuesto actualizado antes de confirmar. Pasaron 160 pruebas Vitest, TypeScript, ESLint, regresión visual, 24 casos de API y dominio (11 omitidos por requerir MariaDB en ese proceso) y seis casos SQLite/MariaDB aislada, incluida auditoría y conservación de PDF. Quedan CI, homologación y la anulación autorizada de emitidos.
2026-12-18 — A/B: la carrera entre eliminar un borrador y agregar una partida se ensayó con dos instancias API y MariaDB aislada usando la misma revisión. Una operación se confirmó y la otra recibió 409; el borrador con partida quedó protegido frente a un segundo intento. No sustituye la prueba en dos equipos.
## B-074 · Backend comercial para Windows y Android

Rama `fix/backend-commercial-quote-delivery`. Se añadió el precio bruto opcional, cálculo decimal, fotografía de emisión, desglose en PDF, lectura de partidas sin importes por obra asignada y búsqueda por SKU o producto sobre referencias manuales. En MariaDB 11.4.13 aislada aprobaron 17 pruebas dirigidas, incluida la aplicación repetida de 018, recuperación de PDF anteriores, restauración del nuevo desglose y el flujo manual de Sodimac. La prueba de revisión cruzada del precio aprobó en MariaDB y SQLite. La [suite del backend para `c1b5a3b`](https://github.com/bastiiiuuu/SEFEL/actions/runs/50384425751) registró 479 pruebas, una omitida por ser específica de SQLite. La reversión aislada conservó el propietario, claves foráneas, disparadores, PDF histórico y precio nuevo. El ensayo de inicio de sesión confirmó 2, 1 y 0 intentos restantes sin revelar información de la cuenta desde el login. La [API se comunicó a Bastián](https://github.com/bastiiiuuu/SEFEL/pull/203#issuecomment-7852834243). Quedan la revisión e integración del [PR #205](https://github.com/bastiiiuuu/SEFEL/pull/205), la homologación física y la entrega final.

## B-075 · Revisión de demostración · 2026-12-20

En `51dfda0`, la API aceptaba precios sobre partidas sin base tributaria y recortaba a 300 caracteres la auditoría del cambio de estado. Dos regresiones reprodujeron los fallos en SQLite. En `fix/demo-budget-consistency` pasaron doce pruebas dirigidas, entre ellas el recorrido financiero con SQLite y MariaDB 11.4.13 aislada desde recursos y partidas hasta PDF, gasto, cierre y corrección. El cliente debe completar la clasificación ante 422. La actualización del backend utiliza el esquema actual. Quedan revisión cruzada y homologación en dispositivos.

En la misma rama, la consulta de recursos que envía el cliente al buscar texto en todas las categorías devolvía una lista vacía. Se reprodujo con un recurso sintético y se corrigió la interpretación de la categoría vacía. Pasaron 14 pruebas dirigidas, 231 pruebas Vitest y 27 pruebas Playwright con Chrome y respuestas simuladas. Se actualizaron los selectores y datos de prueba de acceso, panel y recursos. Las vistas de tablet se probaron a 800 × 1280 y 1280 × 800. La consulta de precios en vivo y la homologación del APK físico quedan a cargo de sus responsables.
