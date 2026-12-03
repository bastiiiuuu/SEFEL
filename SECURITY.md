# Seguridad de SEFEL

Reporta incidencias de seguridad al propietario mediante un canal privado. Incluye la versión, el componente afectado y el impacto observado. Comparte solo datos ficticios o redactados.

Si hay indicios de exposición, el propietario revoca o rota los accesos afectados en sus sistemas de origen, invalida las sesiones y registra la contención. Los respaldos y configuraciones privadas se conservan en almacenamiento restringido. La guía de operación está en [Puesta en marcha central](PUESTA-EN-MARCHA.md).

## Alcance y evidencias

A custodia SSH, claves, certificados privados, sesiones y respaldos comerciales. B recibe exclusivamente resultados sanitizados y fixtures sintéticos. Validar autorización por operación, rol y proyecto en la API. Verificar TOTP, revocación, bloqueo, expiración, TLS, restricciones de exportación y trazabilidad en el entorno pertinente. Los controles de UI complementan a los del servidor. Reportar riesgos residuales y distinguir pruebas aisladas de aceptación comercial.
