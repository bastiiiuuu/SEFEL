# Línea base de lectura local

Ejecutada sobre Windows y Python 3.13 en un Intel Core i5-12450HX con 12 procesadores lógicos. Se generaron 1.000 recursos, 500 partidas y APU, 5.000 componentes, 200 presupuestos, 2.000 líneas, 100 contactos, 50 proyectos activos y 5 cuentas ficticias. Generación del snapshot: 59,8 s. El benchmark usa FastAPI TestClient dentro del proceso, SQLite temporal y una sesión autenticada. Los niveles de concurrencia representan solicitudes en paralelo, no usuarios distintos.

```powershell
python -m pip install -r backend/requirements-test.txt
python backend/tools/generate_staging_snapshot.py RUTA_PRIVADA_NUEVA --confirm-isolated-staging --seed 42
python backend/tools/measure_staging_reads.py RUTA_PRIVADA_NUEVA > resultado-lectura.json
```

Se ejecutan 64 peticiones por nivel y ocho repeticiones por método. La salida JSON conserva promedio, mediana, percentiles, máximo, errores, tamaño y rendimiento de la mezcla. Incluye rol, búsqueda de recursos, partida, composición y costo APU, presupuesto, resumen y finanzas.

| Concurrencia | Mediana del agregado (ms) | p95 / p99 agregado (ms) | Solicitudes mixtas/s |
| ---: | ---: | ---: | ---: |
| 1 | 72,61 | 75,89 | 51,98 |
| 5 | 112,52 | 116,45 | 58,10 |
| 10 | 238,98 | 267,58 | 53,98 |
| 20 | 380,07 | 413,32 | 54,52 |
| 50 | 651,75 | 869,80 | 55,63 |

Las 320 respuestas fueron HTTP 200. Con ocho muestras por método, p95 y p99 coinciden con el máximo observado. La cifra orienta dónde medir con más muestras. El agregado llama a cost_summary por proyecto y el lock local serializa el procesamiento. Falta medir cuánto tiempo se atribuye a la espera frente al costo SQL. Esta corrida no mide carga de escrituras, usuarios distintos, red, uso de CPU/memoria, consultas MariaDB, EXPLAIN o clientes nativos. La regresión de 114 pruebas en MariaDB aislada cubre comportamiento, no rendimiento.
