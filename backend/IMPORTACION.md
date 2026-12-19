# Fuente backend incorporada

Se incorpora el paquete SEFEL-Backend-RC5.zip proporcionado por el desarrollador B el 28 de noviembre de 2026.

SHA-256 del paquete recibido

`B72BD355162D7C851B8A2012BAEC743F045E572CCE618872E9E9D8FD37E2AE27`

El manifiesto original conserva las huellas históricas; los módulos modificados desde la importación ya no coinciden necesariamente con esas huellas. PROVENANCE.json registra la procedencia declarada del RC5 anterior. La identidad de esta fuente con el servidor desplegado sigue pendiente de confirmación del responsable de infraestructura.

Los archivos evidence/ y DEPENDENCIAS-VERIFICADAS.txt son evidencia histórica incluida por el proveedor del ZIP. Las verificaciones nuevas de la rama se registran en PROGRESS.md. Las pruebas adicionales se encuentran en src/test_budget_concurrency.py.

La coincidencia de los 52 archivos corresponde al commit de incorporación `9fd3445`. El manifiesto preserva esa línea base. Las diferencias posteriores en fuentes y herramientas se documentan en PROGRESS-BACKEND.md.

Las cuentas literales incluidas en las pruebas son fixtures de bases temporales. La ejecución central de pruebas requiere una configuración privada local y una instancia MariaDB desechable, conforme a docs/PRUEBAS.md.
