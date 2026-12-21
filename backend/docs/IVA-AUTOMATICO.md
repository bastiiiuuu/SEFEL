# IVA automático para cotizaciones

En borradores, cuando falta una clasificación, el cálculo estima que los materiales tienen IVA incluido recuperable; la mano de obra y los demás recursos se consideran costo completo. La mano de obra se clasifica como tal salvo que se haya elegido ingeniería. Se conservan las elecciones explícitas existentes.

Es una estimación para cotizar: el catálogo no registra si existe factura ni acredita el derecho a crédito fiscal. Las excepciones deben corregirse desde «Revisar IVA de los costos». La tasa de venta se aplica una vez al neto y el PDF conserva la instantánea emitida.

La actualización no requiere migración de esquema. Al emitir, las clasificaciones estimadas del borrador se guardan en sus partidas dentro de la misma transacción. Las cotizaciones ya emitidas no se modifican. Antes de desplegar, verificar la compatibilidad en una restauración aislada, el respaldo externo, la identidad del backend y el procedimiento de reversión vigente.
