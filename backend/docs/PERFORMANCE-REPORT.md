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

## Repetir la medición con MariaDB aislada

Prepara una instancia desechable en loopback con un esquema vacío cuyo nombre empiece con `sefel_test_`. Guarda un JSON privado con `host` igual a `127.0.0.1` y los campos `port`, `database`, `user` y `password`. El ejecutor copia el fixture SQLite e importa esa copia al esquema vacío. Conserva la instancia solo durante el ensayo.

```powershell
python backend/tools/measure_staging_reads.py RUTA_PRIVADA_NUEVA --maria-config RUTA_PRIVADA_CONFIG --repetitions 50 > resultado-mariadb.json
```

Usa la misma semilla, volumen y número de repeticiones para comparar motores. La salida identifica el motor y conserva las métricas originales. Cada nivel comparte una sesión comercial y mide concurrencia de solicitudes dentro de FastAPI. Registra los códigos HTTP distintos de 200 y devuelve código de salida 1 si aparecen. Registra también hardware, versiones y volumen junto a los resultados publicados. La medida no acredita usuarios simultáneos, tráfico por el proxy ni una capacidad comercial de la VPS.

### Ensayo comparativo en el entorno local

La semilla 42 generó 60 recursos, 35 partidas con APU, 25 presupuestos, 10 proyectos activos y cinco cuentas ficticias. Se tomaron 12 muestras por método y nivel, con una sesión comercial. SQLite y MariaDB 11.4.13 respondieron 480 solicitudes cada uno con HTTP 200.

| Solicitudes en paralelo | SQLite, mediana del agregado (ms) | MariaDB, mediana del agregado (ms) |
| ---: | ---: | ---: |
| 1 | 24.04 | 92.86 |
| 5 | 52.54 | 238.53 |
| 10 | 104.99 | 441.01 |
| 20 | 198.25 | 877.10 |
| 50 | 435.32 | 2063.99 |

Las comparaciones sirven como línea base local. El volumen es menor que la línea base SQLite anterior y cada nivel usa una sola cuenta y un cliente dentro del proceso.

## Carga mixta con cuentas distintas

Genera por lo menos un borrador por cuenta comercial. Con 50 cuentas comerciales y un administrador de fixture, el total de cuentas es 51. Usa un esquema MariaDB desechable y vacío por corrida.

```powershell
python backend/tools/generate_staging_snapshot.py RUTA_PRIVADA_NUEVA --confirm-isolated-staging --users 51 --commercial-users
python backend/tools/measure_staging_reads.py RUTA_PRIVADA_NUEVA --maria-config RUTA_PRIVADA_CONFIG --mixed --sessions 50 --repetitions 12 > resultado-mixto.json
```

Cada participante autentica su propia cuenta y edita un borrador sintético distinto. Una vuelta lista las partidas, lee la revisión del borrador y guarda un nombre de ensayo con `If-Match`. El informe separa cada RPC e indica las sesiones por nivel y los conflictos HTTP 409. La autenticación de preparación respeta los límites vigentes de intentos. Las medidas siguen siendo locales y no pasan por el proxy.

En el ensayo local con MariaDB 11.4.13 y dos repeticiones por cuenta, se obtuvieron 516 respuestas HTTP 200 en los niveles de 1, 5, 10, 20 y 50 cuentas. El fixture tenía 60 recursos, 35 partidas, 60 presupuestos y 10 proyectos activos. Hubo 172 guardados de borradores y ningún conflicto 409. SQLite aprobó 36 solicitudes en una comprobación de 1 y 5 cuentas con el mismo fixture.
