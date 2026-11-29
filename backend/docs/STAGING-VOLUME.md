# Datos de volumen para staging

Crear un directorio privado nuevo fuera del checkout. Su carpeta padre debe existir. La confirmación habilita únicamente la generación local de un SQLite nuevo.

```powershell
python backend/tools/generate_staging_snapshot.py RUTA_PRIVADA_NUEVA --confirm-isolated-staging --seed 42
```

| Datos | Predeterminado | Perfil avanzado |
| --- | ---: | ---: |
| Recursos | 1.000 | 10.000 |
| Partidas y APU | 500 de cada uno | 5.000 de cada uno |
| Componentes por APU | 10 | 10 |
| Presupuestos | 200 | 2.000 |
| Líneas por presupuesto | 10 | 10 |
| Contactos | 100 | 1.000 |
| Proyectos aprobados | 50 | 500 |
| Cuentas de ensayo | 5 | 50 |

Opciones avanzadas: `--resources 10000 --items 5000 --budgets 2000 --contacts 1000 --projects 500 --users 50`. También se pueden ajustar `--components-per-apu` y `--lines-per-budget`. La semilla reproduce precios ficticios, composición y cubicaciones. Claves, hashes de autenticación, tiempos de auditoría y metadatos internos de PDF se generan en cada ejecución. El manifiesto describe la carga sin incluir secretos.

`fixture.sqlite3` se puede importar mediante el procedimiento de migración a un esquema MariaDB vacío dentro de una instancia desechable. `accounts.private.json` contiene las claves ficticias, que deben tratarse como privadas. Una ejecución que no termina carece de manifiesto final y no debe emplearse como una carga completa. El generador no recibe URL ni credenciales de MariaDB, se mantiene fuera del servicio comercial y no sobrescribe directorios existentes.

El perfil de volumen prepara datos. La concurrencia, los percentiles por módulo, la presión de conexiones y los costos de consulta requieren una ejecución separada y evidencia por motor. Estos volúmenes no representan capacidad comercial.
