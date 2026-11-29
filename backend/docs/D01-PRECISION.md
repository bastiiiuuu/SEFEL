# D-01 — Precisión de costos y presupuestos

D-01 quedó integrado mediante el PR #10. Los argumentos, nombres de campos y tipos de respuesta RPC se mantienen. La presentación en el cliente se coordina con A de forma independiente.

| Etapa | Regla |
| --- | --- |
| Entradas | Precio y cantidad admiten hasta 4 decimales. Consumo y factor admiten hasta 6. Se conservan sus validaciones. |
| Composición APU | Multiplicar el precio por el consumo y, para una partida, por su factor. Conservar todos los decimales del parcial y del costo unitario. |
| Cubicación | Multiplicar el costo unitario guardado por la cantidad. Redondear el subtotal resultante a 2 decimales con HALF_UP. |
| Total del presupuesto | Sumar los subtotales de línea. En un emitido usar los subtotales congelados. |
| Costo previsto por categoría | Acumular parciales de las líneas guardadas por cantidad. Redondear por categoría y aplicar las asignaciones explícitas existentes. |

La precisión de trabajo de 64 cifras cubre los productos de las cuatro entradas y da margen para sumar sus resultados. Los valores de cálculo se guardan como texto decimal, sin exponente. `apu_breakdown` y `breakdown` conservan el tipo texto para `partial`. Los costos devueltos por `apu_template_cost` y `apu_cost` mantienen el formato `$decimal`. `lines.unit_price` sigue siendo texto y puede contener hasta 16 decimales para nuevas líneas. No se necesita una migración de esquema.

La selección y guardado de una partida toma una nueva fotografía del catálogo, como antes. Un borrador existente conserva el precio y composición que tiene guardados mientras no se vuelva a guardar esa línea. Emitir un borrador existente congela sus subtotales tal como se muestran al momento de emitir. Los emitidos previos y su PDF canónico permanecen bajo las mismas reglas de inmutabilidad. No existe un campo de rendimiento independiente.

## Presentación en el PDF del servidor

El nuevo renderizador imprime el precio unitario exacto con un mínimo de dos decimales y elimina los ceros finales innecesarios. Usa punto para miles y coma decimal. Mantiene subtotales y total a dos decimales. Los importes que exceden el ancho de su columna continúan por grupos de miles. Los PDF canónicos almacenados se entregan por la misma ruta y con los mismos bytes. Cuando no existe PDF almacenado, la generación usa los datos congelados y el diseño vigente.

La representación del servidor permite conciliar la línea multiplicando el unitario por la cubicación y aplicando HALF_UP. Casos históricos con un subtotal congelado bajo una regla anterior conservan ese importe. En finanzas, el previsto por categoría agrega primero y redondea por categoría. Las asignaciones manuales sustituyen ese previsto. La suma de subtotales del presupuesto puede diferir por centavos y la asignación de residuos requiere aprobación aparte.

El caso de aceptación usa precio 0,0049, consumo 1,000001, factor 1,000001 y cantidad 100. El costo unitario de la partida es 0,0049000098000049 y el subtotal final es 0,49. La propuesta para el cliente es aplicar la misma representación en APU, presupuesto detallado, resumen y exportación. La validación y los cambios del EXE corresponden a A.

Un rollback de aplicación conserva las líneas y documentos ya guardados. Si se han creado borradores con la nueva precisión, probar su lectura y el comportamiento de la versión anterior cuando vuelva a guardar una línea. A debe incluir ese caso en la aceptación de rollback si decide desplegar.
