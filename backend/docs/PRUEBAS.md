# Pruebas y límites
run_tests.py descubre todos los test_*.py incluidos; las pruebas GUI se excluyeron de la selección de backend. No son las 124 pruebas de la aplicación completa.

Para integración MariaDB, crear una configuración JSON privada local con host 127.0.0.1, port de la instancia aislada, user, password y database sefel_test_* vacío. Establecer SEFEL_MARIA_TEST_CONFIG apuntando al archivo y ejecutar run_tests.py. La suite verifica migración, provisión de identidad restringida, bloqueo, backup, PDF y API. La provisión genera bases/usuarios locales adicionales; utilizar instancia desechable y detenerla/eliminarla después. El archivo privado no forma parte de esta entrega.

Los tests usan credenciales literales ficticias, tokens generados en memoria y certificados temporales; no son cuentas de producción. Los fixtures no deben reutilizarse en producción. Ver evidence/ para resultados efectivamente ejecutados, distinguiendo omisiones de pruebas reales.

La restauración completa operativa, HTTPS público y versión de la VPS no quedan certificados por estas pruebas locales. server_backup.py y exportaciones están incluidos; validar recuperación integral separadamente antes de desplegar.
