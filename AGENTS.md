# AGENTS.md — Instrucciones obligatorias del proyecto SEFEL 2.0

## Propósito
Este documento define las reglas operativas obligatorias para cualquier agente (IA o humano) que trabaje en SEFEL 2.0. Su objetivo es garantizar continuidad, trazabilidad y calidad independientemente del modelo o sesión utilizado.

## Reglas de oro

### 1. Documentación persistente
- **Siempre** actualiza `PROGRESS.md` después de cada fase o tarea significativa.
- **Siempre** registra decisiones técnicas en `DECISIONS.md` con justificación.
- **Siempre** anota problemas en `KNOWN-ISSUES.md` (reproducibles, con pasos).
- Antes de comenzar cualquier trabajo, **lee**: `AGENTS.md`, `PROGRESS.md`, `DECISIONS.md`, `KNOWN-ISSUES.md`.

### 2. Git y control de versiones
- Partir de `main` actualizado y trabajar en `develop/frontend`, `develop/backend` o ramas por funcionalidad; nunca trabajar directamente en `main`.
- Commits pequeños, atómicos y descriptivos (conventional commits).
- No `force push`. No merges directos a `main`.
- Separa cambios: visuales, funcionales, infraestructura, base de datos.

### 3. Calidad de código
- TypeScript estricto (`strict: true`). No `any` innecesario.
- ESLint + Prettier configurados y pasando.
- Pruebas automatizadas para cada funcionalidad nueva.
- No desactives pruebas/validaciones para "pasar" el CI.
- Corrige la causa raíz, no el síntoma.

### 4. Seguridad
- Nunca commits credenciales, tokens, claves privadas, BD de producción.
- Cliente: solo HTTPS a API. Nunca conexión directa a MariaDB.
- Validación de certificados TLS obligatoria.
- Capacidad Tauri: mínimo privilegio (`tauri.allowlist` restrictivo).
- CSP configurada. Sin telemetría externa sin autorización.

### 5. Precisión monetaria
- **Nunca** `float`/`number` JS para dinero autoritativo.
- Usar `Decimal` (Python) y representaciones exactas en contrato API.
- Formato chileno `es-CL` (punto miles, coma decimal).
- 2 decimales obligatorios. Redondeo `ROUND_HALF_UP`.

### 6. Backend existente
- **No reemplazar** el servidor Python por Node/Rust/Firebase sin análisis previo.
- Extender API solo cuando la nueva interfaz lo justifique documentadamente.
- Mantener compatibilidad RC5 durante transición.

### 7. Base de datos
- MariaDB centralizada. Una base limpia se prepara de manera independiente; el cambio de base de producción requiere autorización expresa y respaldo previo.
- Migraciones versionadas, probadas en BD aislada, con rollback documentado.
- No `DROP TABLE` en producción sin procedimiento aprobado.

### 8. Pruebas
- No marcar como aprobada ninguna prueba no ejecutada realmente.
- Distinguir: pruebas navegador vs. EXE compilado (Playwright + Tauri).
- Resistencia: VPS caída, timeout, sesión expirada, concurrencia, volúmenes.

### 9. Distribución
- Objetivo: `SEFEL.exe` portable (x64 Windows).
- WebView2: dependencia documentada. Instalador alternativo si necesario.
- SHA-256 de artefactos finales. Firma criptográfica (claves dev separadas).

### 10. Diseño — SEFEL Glass
- Tokens centralizados en `src/theme/tokens.ts`. Sin colores/espaciados hardcoded.
- Glassmorphism elegante, no neón. Contraste WCAG AA mínimo.
- Modo claro/oscuro/sistema. Animaciones reducidas respetadas.
- Accesibilidad: foco visible, navegación teclado, ARIA.

---

## Flujo de trabajo por fases (resumen)

| Fase | Descripción | Entregable clave |
|------|-------------|------------------|
| 0 | Auditoría completa RC5, backup, entorno | Matriz de trazabilidad, `REQUIREMENTS-MATRIX.md` |
| 1 | Backend, contrato API, permisos | `API-CONTRACT.md`, esquemas BD |
| 2 | Arquitectura Tauri, config proyecto | `package.json`, `Cargo.toml`, `tauri.conf.json` |
| 3 | Sistema diseño Glass, temas, componentes base | `DESIGN-SYSTEM.md`, componentes reutilizables |
| 4 | Navegación, Login, Dashboard | Pantallas funcionales |
| 5 | Recursos, Partidas, APU | CRUD completos + validaciones |
| 6 | Presupuestos, Emisión, PDF | Flujo completo + inmutabilidad emitidos |
| 7 | Proyectos, Reportes, Gráficas | Seguimiento financiero + 5 reportes |
| 8 | Administración, Permisos, Config | Usuarios, roles, auditoría, preferencias |
| 9 | Integración real API + MariaDB prueba | E2E passing |
| 10 | Sincronización, concurrencia, errores | Optimistic locking, idempotencia, reconexión |
| 11 | Regresión, rendimiento, revisión visual | `TEST-REPORT.md`, capturas |
| 12 | Compilación Windows, empaquetado | `SEFEL.exe`, instalador, SHA-256 |
| 13 | Auditoría interna, entrega Codex | `HANDOFF-CODEX.md` completo |

---

## Comandos de referencia rápida

```bash
# Desarrollo frontend
cd desktop && npm run dev

# Desarrollo Tauri
cd desktop && npm run tauri dev

# Lint + typecheck
cd desktop && npm run lint && npm run typecheck

# Tests
cd desktop && npm run test        # Vitest + RTL
cd desktop && npm run test:e2e    # Playwright
cd backend && python -m pytest    # Backend tests

# Build
cd desktop && npm run build
cd desktop && npm run tauri build
```

---

## Contacto / Escalación
- Bloqueos externos (VPS, certificados, DNS): documentar en `KNOWN-ISSUES.md` y avanzar tareas independientes.
- Decisiones arquitectónicas mayores: registrar en `DECISIONS.md` antes de implementar.
- Cambios de alcance: requerir confirmación explícita del usuario.

---

## Reglamento colaborativo obligatorio

Leer íntegramente el reglamento siguiente antes de trabajar. Complementa las reglas anteriores; en la organización de responsabilidades, ramas e infraestructura se aplica este reglamento. La incorporación de estas reglas no autoriza operaciones de producción.

# SEFEL 2.0 — Reglamento de desarrollo colaborativo y control de infraestructura

## 1. Objetivo

Garantizar que ambos desarrolladores puedan trabajar simultáneamente sobre SEFEL 2.0 sin sobrescribir código, eliminar funcionalidades existentes, generar conflictos innecesarios ni comprometer la infraestructura de producción.

Estas reglas se aplican a los desarrolladores y a cualquier agente de inteligencia artificial utilizado durante el proyecto.

## 2. Responsabilidades del desarrollador A

Responsable del frontend, aplicación de escritorio e infraestructura.

Áreas asignadas:

- React.
- TypeScript.
- Tauri.
- Rust.
- Diseño UI/UX.
- Componentes visuales.
- Dashboard.
- Tablas.
- Gráficas.
- Formularios.
- Descargas nativas.
- Integración del cliente con la API.
- Pruebas del cliente.
- Compilación Windows.
- Instalador.
- Distribución.
- Administración de la VPS.
- Certificados HTTPS.
- Configuración de infraestructura.
- Credenciales de producción.
- Despliegues y respaldos de producción.

Es el único desarrollador autorizado para acceder directamente a la VPS.

## 3. Responsabilidades del desarrollador B

Responsable del backend, reglas de negocio y base de datos.

Áreas asignadas:

- Python.
- FastAPI.
- MariaDB.
- Contrato API.
- Autenticación.
- Autorización.
- Sesiones.
- Seguridad del servidor.
- Reglas de negocio.
- Cálculos económicos.
- Precisión decimal.
- Códigos automáticos.
- Concurrencia.
- Inmutabilidad de presupuestos.
- Generación de documentos.
- Migraciones.
- Restauración.
- Pruebas de integración.
- Entorno backend de desarrollo.

No dispone de acceso directo a la VPS de producción.

Puede preparar modificaciones, migraciones, scripts y procedimientos de despliegue, pero no ejecutarlos en producción.

## 4. Propiedad de archivos

Cada desarrollador debe modificar exclusivamente los archivos correspondientes a su área.

El desarrollador A controla:

- desktop/src/
- desktop/src-tauri/
- Configuraciones de compilación del cliente.
- Pruebas frontend.
- Instaladores y distribución.

El desarrollador B controla:

- Código fuente del backend Python.
- database/
- Migraciones.
- Scripts de respaldo y restauración.
- Pruebas backend.
- desktop/start_backend.py

Los archivos compartidos deben modificarse de manera coordinada:

- AGENTS.md
- API-CONTRACT.md
- REQUIREMENTS-MATRIX.md
- DECISIONS.md
- PROGRESS.md
- CHANGELOG.md
- HANDOFF-CODEX.md

No modificar archivos pertenecientes al otro desarrollador sin acuerdo previo.

## 5. Reglas Git

Trabajar siempre desde la versión actualizada de main.

Utilizar ramas independientes:

- develop/frontend
- develop/backend

Crear ramas adicionales por funcionalidad cuando resulte conveniente.

Queda prohibido:

- Trabajar directamente sobre main.
- Sobrescribir cambios del otro desarrollador.
- Ejecutar force push sin coordinación y autorización expresa.
- Utilizar reset --hard como método habitual de resolución de conflictos.
- Eliminar funcionalidades ajenas sin autorización.
- Realizar formateos masivos fuera del área asignada.
- Reemplazar módulos completos sin justificación.
- Subir contraseñas, tokens, bases reales o respaldos de producción.

Todos los cambios deben incorporarse mediante Pull Requests.

Cada Pull Request debe indicar:

- Objetivo.
- Archivos modificados.
- Funcionalidades afectadas.
- Cambios de contrato API.
- Pruebas realizadas.
- Riesgos.
- Dependencias.
- Migraciones necesarias.
- Impacto sobre el otro desarrollador.

## 6. Contrato API

API-CONTRACT.md será la referencia compartida entre frontend y backend.

Antes de modificar endpoints, argumentos RPC, estructuras de respuesta, estados, formatos monetarios o mecanismos de concurrencia, ambos desarrolladores deberán acordar el cambio.

El desarrollador backend no debe modificar directamente las pantallas del cliente para adaptar cambios de API.

El desarrollador frontend no debe modificar reglas de negocio del backend para resolver problemas visuales.

Mantener compatibilidad con versiones anteriores cuando resulte razonable.

Documentar cualquier cambio incompatible y su procedimiento de transición.

## 7. Entornos

Separar estrictamente:

DEV: desarrollo local con datos ficticios.

STAGING: entorno aislado de integración y pruebas.

PROD: infraestructura operativa administrada exclusivamente por el desarrollador A.

Nunca utilizar credenciales de producción en fixtures de pruebas.

Nunca ejecutar pruebas destructivas sobre producción.

Nunca utilizar la base de producción para verificar migraciones experimentales.

## 8. Administración de la VPS

El desarrollador A es el único responsable de:

- Acceso SSH, RDP o consola.
- Servicios del sistema.
- Configuración de red.
- Firewall.
- Certificados.
- Proxy inverso.
- Variables de entorno.
- Credenciales.
- MariaDB de producción.
- Despliegues.
- Reinicio de servicios.
- Respaldos.
- Restauración de producción.

Ningún agente de programación debe modificar la VPS sin autorización específica del desarrollador A para esa operación.

Tener acceso técnico a la infraestructura no constituye autorización automática para modificarla.

## 9. Solicitudes de cambio de infraestructura

Cuando el desarrollador B necesite cambios en producción, deberá preparar una solicitud que incluya:

1. Identificador de solicitud.
2. Objetivo.
3. Justificación.
4. Commit correspondiente.
5. Archivos afectados.
6. Comandos exactos.
7. Dependencias necesarias.
8. Impacto sobre los servicios.
9. Impacto sobre la base de datos.
10. Riesgos.
11. Respaldo requerido.
12. Evidencia de pruebas aisladas.
13. Procedimiento de ejecución.
14. Procedimiento de rollback.
15. Comprobaciones posteriores.

El desarrollador A revisará y autorizará la operación antes de ejecutarla.

No ejecutar comandos de producción que no hayan sido comprendidos y revisados.

## 10. Migraciones y base de datos

Todas las modificaciones del esquema deben estar versionadas.

No utilizar scripts de eliminación y recreación como sustituto de migraciones sobre bases existentes.

Las migraciones deben probarse en una instancia MariaDB aislada.

Preparar y comprobar procedimientos de respaldo y restauración.

La nueva base limpia deberá crearse de manera independiente, sin eliminar la base existente.

No incorporar datos DEMO en producción.

No introducir cuentas administrativas con contraseñas predeterminadas.

El cambio definitivo de base de datos requiere autorización expresa y respaldo previo.

## 11. Credenciales y seguridad

No compartir:

- Contraseñas reales.
- Tokens.
- Claves privadas.
- Certificados privados.
- Credenciales MariaDB.
- Credenciales SSH.
- Archivos de sesión.
- Respaldos con información sensible.

Las credenciales de producción serán gestionadas por el desarrollador A.

Los agentes deben trabajar con variables de entorno y valores ficticios.

Ante una posible exposición de credenciales, documentar el hallazgo y notificar inmediatamente al responsable.

La rotación de credenciales reales deberá ser coordinada y ejecutada por el desarrollador A.

## 12. Conservación de funcionalidades

No eliminar funcionalidades existentes únicamente porque no se comprenda su finalidad.

Revisar:

- Documento oficial de delimitación.
- Requisitos posteriores.
- Matriz de trazabilidad.
- Decisiones de arquitectura.
- Código existente.
- Pruebas.
- Historial Git.

Si existe una contradicción, documentarla y resolverla conjuntamente antes de introducir un cambio incompatible.

Conservar las correcciones de auditoría ya integradas mediante el Pull Request #2.

## 13. Alcance académico

Utilizar Delimitacion_Proyecto_SEFEL.docx como referencia principal.

Priorizar:

- Recursos.
- Partidas.
- APU.
- Presupuestos.
- Cinco reportes obligatorios.

Las funcionalidades complementarias no sustituyen los requisitos obligatorios.

Las ampliaciones fuera del alcance original requieren autorización docente.

No introducir nuevas funcionalidades que comprometan la estabilidad del sistema.

## 14. Pruebas

Cada desarrollador debe ejecutar las pruebas correspondientes a su área antes de solicitar la integración.

Las pruebas con API simulada deben identificarse como simuladas.

Las pruebas contra MariaDB deben realizarse en una instancia aislada.

No declarar que una funcionalidad está completamente operativa si solamente se ha comprobado que compila.

Las funcionalidades compartidas deben validarse mediante pruebas de integración.

## 15. Compilación y distribución

El desarrollador A será responsable de generar los ejecutables oficiales.

No actualizar los binarios definitivos antes de integrar y probar las modificaciones de ambos desarrolladores.

Cada distribución debe incluir:

- Versión.
- Commit de origen del cliente.
- Commit compatible del backend.
- Hashes SHA-256.
- Dependencias.
- Registro de compilación.
- Resultados de pruebas.

Preparar firma digital cuando corresponda.

No desactivar antivirus ni aplicar técnicas de evasión.

## 16. Despliegue

Antes de desplegar:

- Integrar cambios.
- Revisar Pull Requests.
- Ejecutar pruebas.
- Comprobar compatibilidad.
- Respaldar producción.
- Verificar posibilidad de restauración.
- Preparar rollback.
- Obtener autorización.

Después de desplegar:

- Comprobar servicios.
- Comprobar conexión HTTPS.
- Comprobar autenticación.
- Comprobar versión.
- Realizar verificaciones operativas autorizadas.
- Revisar registros.
- Documentar el resultado.

Si se detecta un fallo crítico, detener el despliegue y aplicar el procedimiento de recuperación.

## 17. Coordinación obligatoria

Ningún desarrollador ni agente debe asumir el control completo del proyecto.

Cada uno debe trabajar exclusivamente dentro del área asignada.

Si necesita una modificación en el área del otro, deberá documentar la dependencia y solicitar coordinación.

No sobrescribir ni revertir modificaciones ajenas para resolver rápidamente un problema.

La prioridad es conservar la integridad del trabajo de ambos desarrolladores, garantizar el cumplimiento académico y mantener la estabilidad de producción.

## Especificación vigente

Consultar ESPECIFICACION-MAESTRA.md para el alcance, las decisiones aprobadas y los criterios de aceptación. Las instrucciones anteriores se conservan donde sean compatibles. La coordinación entre A y B permite trabajar sobre frontend y backend conservando responsabilidades y trazabilidad.
