# Pruebas y límites

Desde la raíz del repositorio, con las dependencias de `backend/requirements-test.txt` instaladas:

```powershell
python backend/tools/run_tests.py
```

El ejecutor descubre los módulos `test_*.py` y excluye tres métodos de interfaz gráfica del módulo mixto `test_rc2_review`. El total puede cambiar al integrar pruebas. Registra el commit, los motores usados y las omisiones al citar una ejecución.

En `2986ed4`, la suite de backend ejecutada en Linux con MariaDB 11.4 pasó 439 pruebas. Incluye las regresiones de pagos, restauración lógica y nativa, y datos de los cinco reportes académicos. [Ejecución de backend en main](https://github.com/bastiiiuuu/SEFEL/actions/runs/50004093935)

## Integración con MariaDB

Usa una instancia desechable en loopback, con un esquema vacío cuyo nombre empiece con `sefel_test_`. Prepara un archivo JSON local y privado con los campos `host` (`127.0.0.1`), `port`, `user`, `password` y `database`. Configura `SEFEL_MARIA_TEST_CONFIG` con la ruta de ese archivo y ejecuta la suite. Los ensayos abarcan migración, provisión de identidades restringidas, bloqueo, respaldo, PDF y API.

Los casos que crean esquemas propios registran su limpieza por nombre exacto después de crearlos. Para verificar B-071, compara el inventario de esquemas y cuentas locales antes y después de la suite. Usa una fila de control sintética en un esquema ajeno a los fixtures para comprobar que se conserva. En el ensayo de `c71afa3` pasaron 393 pruebas con MariaDB 11.4.13, los inventarios coincidieron y la fila de control se conservó. [Evidencia de B-071](https://github.com/bastiiiuuu/SEFEL/pull/167#issuecomment-7718807668)

Para revisar una implementación de limpieza, compara los conjuntos completos de nombres de esquema y de parejas cuenta/host en la misma instancia aislada. Los recuentos por sí solos pueden ocultar la sustitución de un esquema o una cuenta. Revisa también la fila de control tras los casos de provisión y restauración fallidas.

Usa credenciales ficticias, tokens y certificados temporales. Mantén el archivo de configuración fuera del repositorio y retira la instancia desechable al terminar. La restauración operativa, el HTTPS público y la versión instalada en la VPS requieren evidencia de homologación en el entorno autorizado.
