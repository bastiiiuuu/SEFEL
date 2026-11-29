# H09 — Revisión asociada al formulario

El backend ofrece una revisión propia por presupuesto en `X-SEFEL-Budget-Revision`. Los clientes anteriores mantienen la revisión global y A tiene la especificación de integración y aceptación en [CR-01-02-03.md](CR-01-02-03.md). H09 del cliente sigue abierto hasta que A use esa revisión para las ediciones y se compruebe el recorrido con dos clientes.

## Estado de la entrega B

El backend RC5 recibido aplica If-Match correctamente cuando el cliente conserva la revisión recibida junto con los datos editados. La pérdida de cambios demostrada ocurre cuando el cliente reemplaza esa revisión por la de una consulta posterior de otra pantalla.

Esta entrega incorpora la fuente RC5 y pruebas del contrato existente. La corrección integral requiere integrar el ajuste del cliente con el desarrollador A. Hasta esa integración, H09 permanece abierto para el cliente publicado.

## Reproducción

1. B consulta budget y conserva tanto el objeto como X-SEFEL-Revision.
2. A cambia el nombre del proyecto y guarda.
3. B consulta resources y recibe una revisión global más reciente.
4. B intenta guardar el objeto antiguo.

Si B envía la revisión del paso 1, el servidor devuelve 409 y conserva el cambio de A. Si B envía la revisión del paso 3, el servidor interpreta que trabaja con la información actual y puede aceptar la sobrescritura. El servidor no puede deducir qué datos visualizó el formulario a partir de esa cabecera.

## Integración necesaria del cliente

- Conservar la revisión de cada respuesta junto con los datos de esa respuesta, incluso si otras respuestas llegan fuera de orden.
- Capturar esa revisión cuando se abre o comienza a editar el formulario. El refresco de caché no debe sustituirla mientras existan cambios locales.
- Enviar esa revisión explícitamente como If-Match. El transporte no debe reemplazar una cabecera explícita por la variable global.
- Mantener la misma precondición después de un conflicto o de un fallo de red. Evitar reintentar automáticamente con una revisión obtenida por otra consulta.
- Mostrar el conflicto y conservar las entradas del usuario. Recargar explícitamente el registro para revisar los cambios antes de guardar otra vez.
- Aplicar el mismo criterio a la edición de cubicación y a la confirmación de emisión, con la revisión de los datos presentados al usuario.
- Ante una respuesta sin revisión válida, impedir la escritura basada en esos datos y solicitar recarga.

El mecanismo sigue utilizando POST /v1/call, los argumentos RPC originales y las cabeceras If-Match/X-SEFEL-Revision. La fuente RC5 no necesita una migración para este ajuste. El backend mantiene las respuestas y operaciones de los clientes anteriores.

## Pruebas B

`src/test_budget_concurrency.py` utiliza dos instancias de la aplicación y dos sesiones independientes. Ejecuta dos escenarios por motor, primero con SQLite y después con MariaDB cuando está configurada la instancia aislada.

- Lectura de otro recurso durante una edición, rechazo 409 y comprobación de que persiste el cambio de A.
- Reintentos con la revisión inicial que siguen siendo rechazados y recarga explícita que permite un guardado conservando los cambios ajenos.

La prueba MariaDB requiere la configuración privada de ensayo documentada en PRUEBAS.md. Crea bases sefel_test_concurrency_* dentro de la instancia desechable. La parada y limpieza pertenecen al proceso que administra esa instancia.

La fase siguiente añadió carreras sincronizadas de alta, emisión y recuperación de PDF. Las dos aplicaciones tienen locks Python independientes. `MariaStore` adquiere `GET_LOCK` para el esquema al abrir la conexión y la cierra al terminar cada operación. Esa conexión conserva el lock durante la comprobación de la revisión, la escritura, la confirmación y el cálculo de la nueva revisión. Una pérdida de la respuesta después de confirmar se representa repitiendo la misma solicitud con su revisión original. Recibe 409 y el registro creado permanece. Consultar el resultado antes de decidir si se envía una nueva operación con otra revisión.

Las operaciones de dominio en `WRITES` comprueban la revisión. `document_bytes` puede materializar por primera vez el documento de un presupuesto emitido y preserva su semántica RPC de lectura recuperable. El lock de MariaDB y la identidad única del documento protegen la generación concurrente. Una respuesta fuera de orden en el cliente sigue siendo parte de la prueba de aceptación de A.

## Aceptación conjunta

Ejecutar los cuatro pasos desde dos clientes reales. B debe recibir un aviso y el proyecto debe conservar el nombre guardado por A. Repetir mientras llegan respuestas fuera de orden y con un formulario que recibe una invalidación de caché. Los registros de API o las aserciones deben confirmar que la revisión enviada coincide con la capturada al editar.

Las pruebas de protocolo acreditan el contrato del servidor. El cierre de H09 requiere además la prueba del recorrido del cliente ajustado.
