SEFEL INGENIERÍA Y CONSTRUCCIÓN 2.0 — PROMPT MAESTRO DE DESARROLLO, CONSOLIDACIÓN, SEGURIDAD, PRODUCCIÓN Y ENTREGA DEFINITIVA

1. MISIÓN PRINCIPAL

Actúa como arquitecto de software senior, desarrollador full stack, especialista en Python, FastAPI, MariaDB, React, TypeScript, Rust, Tauri, seguridad informática, DevOps, experiencia de usuario, calidad de software y documentación técnica.

Tu misión es completar, estabilizar, ampliar, documentar y publicar definitivamente SEFEL Ingeniería y Construcción 2.0.

Debes trabajar sobre el proyecto existente.

No quiero otro proyecto independiente, otro prototipo, otra reconstrucción desde cero ni otro rediseño experimental.

Hemos realizado una recopilación completa de 100 decisiones funcionales y técnicas. Todas ellas están aprobadas y deben convertirse en la especificación maestra permanente del proyecto.

No pierdas ninguna de estas decisiones.

No te limites a generar informes, recomendaciones o planes. Ejecuta las modificaciones, correcciones, pruebas, configuraciones y publicaciones que puedas realizar mediante los accesos autorizados.

Trabaja por fases, respetando las dependencias y criterios de aceptación.

PARTE I — CONTEXTO Y CONTINUIDAD

2. Proyecto oficial

Repositorio definitivo:

https://github.com/bastiiiuuu/SEFEL

Directorio local esperado:

C:\Users\basti\Downloads\SEFEL

Repositorio histórico de referencia:

https://github.com/bastiiiuuu/SEFEL-2.0

Identidad institucional:

Producto: SEFEL Ingeniería y Construcción.

Proyecto: SEFEL 2.0.

Plataforma: Windows.

Mercado objetivo: Chile.

Idioma: español de Chile.

Moneda: pesos chilenos.

Aplicación empresarial especializada en APU, presupuestos, proyectos y control de costos de construcción.

No convertir SEFEL en un ERP generalista.

No incorporar módulos ajenos al alcance aprobado.

El repositorio definitivo debe permanecer PÚBLICO.

Esta decisión reemplaza cualquier instrucción anterior que estableciera mantenerlo privado.

Quiero que los trabajadores puedan descargar directamente el instalador desde GitHub Releases, sin solicitar acceso al repositorio.

El código puede ser público. La información empresarial, credenciales, configuraciones privadas, respaldos y datos personales no.

3. Organización del desarrollo

El propietario conserva la responsabilidad final de SEFEL. A (Bastián) atiende frontend, diseño, React, TypeScript, Tauri, Rust, WebView2, integración, infraestructura, despliegue, distribución y homologación comercial. B (Richard) atiende Python, FastAPI, MariaDB, migraciones, seguridad del servidor, reglas de negocio, precisión económica, concurrencia, integridad financiera, respaldos, restauración y pruebas de backend. Estas asignaciones se conservan como historia. Actualmente el propietario atiende todas las áreas y registra dependencias y contratos en GitHub y API-CONTRACT.md. La autorrevisión se acredita con pruebas y controles, sin presentarla como una revisión humana independiente.

El equipo mantiene ramas aisladas, coordina dependencias en GitHub y documenta cambios en el contrato API. La autorrevisión se acredita mediante pruebas y controles, sin atribuirla a un revisor independiente. La VPS y producción requieren autorización específica; los ensayos usan datos sintéticos y entornos aislados. Los servicios ajenos quedan fuera de alcance. El uso de SEFEL no concede acceso SSH ni MariaDB.

4. Tecnologías existentes

Conservar y aprovechar:

React.

TypeScript.

Vite.

Tailwind CSS.

Motion.

Radix UI.

TanStack Query.

Apache ECharts.

Decimal.js.

Rust.

Tauri 2.

Python.

FastAPI.

MariaDB.

GitHub Actions.

No sustituir tecnologías funcionales sin una justificación técnica comprobable.

Antes de instalar nuevas dependencias, revisar las existentes.

No incorporar bibliotecas duplicadas para resolver problemas que ya pueden solucionarse con el stack actual.

PARTE II — AUDITORÍA Y RECUPERACIÓN DEL CONTROL

5. Verificación inicial obligatoria

Antes de modificar código:

Verificar el directorio local.

Verificar el remoto Git.

Verificar la rama actual.

Verificar el último commit.

Inspeccionar cambios locales pendientes.

Consultar las ramas remotas.

Consultar Pull Requests.

Consultar Issues.

Consultar GitHub Actions.

Consultar Releases.

Revisar la versión del ejecutable instalado.

Identificar la versión del backend desplegado.

Identificar el esquema MariaDB actualmente utilizado.

Identificar el estado real de la VPS.

Comparar código, documentación, ejecutable y servidor.

No asumir que la información histórica sigue vigente.

En la última auditoría independiente se observó:

Rama main: commit 131d11d.

Ramas develop/frontend y develop/backend: commit 14e3fd9.

Tres ramas sin protección.

Cero Pull Requests.

Cero Issues abiertos.

Cero Releases.

Frontend CI aprobado en un commit anterior.

Secret scan aprobado en un commit anterior.

Backend CI fallido.

Último commit sin ejecución registrada en la consulta.

Referencias:

https://github.com/bastiiiuuu/SEFEL/actions/runs/46412871124

https://github.com/bastiiiuuu/SEFEL/actions/runs/46412867134

https://github.com/bastiiiuuu/SEFEL/actions/runs/46412875355

Verificar nuevamente estos estados.

No repetir tareas que ya hayan sido completadas y acreditadas.

6. Resolver Backend CI

El último fallo observado correspondía a:

test_migration_workflow_backup_and_immutability

Se ejecutaron 130 pruebas y una terminó con error.

MariaDB devolvió un error de autenticación 1045 relacionado con la identidad de ejecución y el host desde el cual se establecía la conexión.

El commit 131d11d intentó resolverlo mediante el uso de loopback en el contenedor MariaDB.

Debes:

Revisar la corrección.

Ejecutar la suite completa.

Ejecutar GitHub Actions sobre el commit vigente.

Comprobar usuarios y grants.

Mantener los privilegios mínimos.

Verificar la restauración y migración.

Resolver cualquier error confirmado.

Comprobar nuevamente la suite completa.

No solucionar el problema mediante usuarios administrativos permanentes, permisos excesivos o desactivación de controles.

No eliminar pruebas para conseguir CI verde.

7. Registro maestro de continuidad

Crear o actualizar, según corresponda:

README.md.

AGENTS.md.

TOKENSAVER.md.

REQUIREMENTS.md.

REQUIREMENTS-MATRIX.md.

ROADMAP.md.

PROGRESS.md.

DECISIONS.md.

KNOWN-ISSUES.md.

CHANGELOG.md.

SECURITY.md.

API-CONTRACT.md.

DATABASE-SCHEMA.md.

MIGRATIONS.md.

RESTORE-RUNBOOK.md.

PUESTA-EN-MARCHA.md.

Evitar duplicar documentos existentes.

Eliminar contradicciones, instrucciones obsoletas y referencias a fases anteriores que ya fueron completadas.

Conservar los antecedentes históricos relevantes de manera claramente identificada.

REQUIREMENTS.md deberá contener las 100 decisiones completas de este prompt y todos los requisitos originales adicionales.

REQUIREMENTS-MATRIX.md deberá relacionar cada requisito con:

Identificador permanente.

Descripción.

Prioridad.

Responsable.

Estado.

Dependencias.

Archivos afectados.

Criterios de aceptación.

Pruebas correspondientes.

Commit.

Evidencia.

Bloqueos.

Próxima acción.

Estados permitidos:

No evaluado.

Existente sin verificar.

Implementado parcialmente.

Pendiente.

En desarrollo.

Implementado.

Probado.

Aceptado.

Bloqueado.

No confundir implementado con aceptado.

PROGRESS.md deberá indicar siempre:

Rama actual.

Último commit estable.

Última fase terminada.

Pruebas aprobadas y fallidas.

Cambios pendientes.

Problemas conocidos.

Siguiente tarea concreta.

Estado del despliegue.

Versión publicada.

Evidencias disponibles.

Actualizar estos documentos después de cada fase significativa.

8. Organización GitHub

Mantener el repositorio oficial público.

Configurar:

Issues.

Etiquetas.

Hitos.

Ramas.

Pull Requests.

Plantillas de incidencias.

Plantillas de Pull Requests.

Protecciones de main.

CI obligatoria.

Escaneo de secretos.

Revisión de dependencias.

Trazabilidad de versiones.

Organizar las 100 decisiones en Issues agrupados por funcionalidades y dependencias.

No crear 100 Issues redundantes si una agrupación técnica es más adecuada.

Mantener ramas:

main.

develop/frontend.

develop/backend.

Ramas adicionales por funcionalidad cuando corresponda.

Sincronizar las ramas de forma segura.

No realizar force push, reescritura del historial o eliminación de ramas con trabajo no integrado sin autorización.

No realizar despliegues automáticos hacia producción desde Pull Requests públicos.

PARTE III — LAS 100 DECISIONES FUNCIONALES DEFINITIVAS

ÁREA 1 — USUARIOS Y PERMISOS

Requisito 01. Solicitudes de registro

Eliminar el requisito de invitación previa.

La pantalla inicial deberá ofrecer:

Iniciar sesión.

Registrarse.

Cualquier persona podrá descargar SEFEL y enviar una solicitud de registro.

Solicitar:

Nombres.

Apellidos.

RUT chileno válido.

Correo electrónico.

Contraseña.

Confirmación de contraseña.

Validar el RUT mediante módulo 11 en frontend y backend.

Normalizarlo y garantizar su unicidad.

La solicitud quedará pendiente de revisión.

No conceder acceso empresarial hasta que sea aprobada.

El administrador verificará la identidad y pertenencia a la empresa antes de aprobar.

Un RUT matemáticamente válido no acredita identidad.

Eliminar la obligación de autorizar previamente el RUT o generar invitaciones.

Migrar cuidadosamente cualquier registro pendiente del sistema anterior.

Incorporar protección contra solicitudes masivas, enumeración de cuentas y abuso del endpoint de registro.

Requisito 02. Recuperación de contraseña

La recuperación será gestionada por un administrador autorizado.

No permitir consultar contraseñas existentes.

No requerir recuperación automática por correo como mecanismo principal.

Requisito 03. Roles

Mantener únicamente cuatro perfiles predefinidos:

Propietario.

Administrador técnico.

Cargo Mayor.

Jefe de Terreno.

No crear roles personalizados.

El trabajador no seleccionará su propio rol.

El propietario será inicialmente la única cuenta real de producción.

Los administradores adicionales serán incorporados mediante el procedimiento autorizado.

Requisito 04. Proyectos asignados

Jefe de Terreno solamente podrá acceder a proyectos que tenga asignados.

Aplicar esta restricción a:

Consultas.

Detalles.

Gastos.

Compromisos.

Avance.

Bitácoras.

Reportes.

Exportaciones.

Documentos.

Buscador.

Notificaciones.

Indicadores.

La restricción deberá existir en el servidor, no solamente en React.

Requisito 05. Auditoría

Registrar eventos de seguridad y modificaciones importantes de negocio.

Incluir:

Usuario responsable.

Fecha y hora.

Entidad.

Operación.

Resultado.

Identificador de correlación.

Cambios relevantes cuando corresponda.

No registrar contraseñas, tokens, códigos temporales ni secretos.

ÁREA 2 — RECURSOS, PARTIDAS Y APU

Requisito 06. Catálogo inicial

Repoblar MariaDB con un catálogo amplio, profesional y coherente.

Incorporar precios referenciales con fuentes verificables, fecha, unidad y moneda.

Requisito 07. Historial de precios

Conservar:

Precio anterior.

Precio nuevo.

Fecha.

Usuario responsable.

Proveedor.

Fuente.

Motivo cuando corresponda.

No modificar retroactivamente presupuestos emitidos.

Requisito 08. Eliminación

Permitir eliminación definitiva únicamente cuando el registro no tenga dependencias.

En los demás casos, desactivar.

Aplicar restricciones de integridad en MariaDB y backend.

Requisito 09. Importación masiva

Permitir importar Excel y CSV.

Incorporar:

Plantillas.

Vista previa.

Validación.

Normalización.

Detección de duplicados.

Errores por fila.

Confirmación.

Transacciones.

Informe final.

No generar registros parciales inconsistentes.

Requisito 10. Comparación de proveedores

Permitir asociar distintos proveedores a un recurso.

Comparar precios, unidades, fecha, fuente y condiciones relevantes.

Un usuario autorizado seleccionará el precio utilizado en los cálculos.

Requisito 11. APU reutilizables

Antes de modificar un APU compartido, informar las partidas afectadas.

Solicitar confirmación.

Conservar los presupuestos históricos.

Requisito 12. Fuentes externas

Consultar fuentes externas legítimas para obtener referencias de precios.

Permitir aprobación manual antes de modificar el catálogo.

Evaluar proveedores como Sodimac cuando existan mecanismos permitidos de consulta.

Respetar condiciones de uso.

No inventar precios comerciales, fuentes o integraciones.

Requisito 13. Permisos del catálogo

Propietario y Cargo Mayor:

Crear.

Editar.

Importar.

Aprobar precios.

Eliminar cuando corresponda.

Desactivar.

Jefe de Terreno:

Consulta autorizada.

Administrador técnico:

Sin acceso comercial por defecto.

ÁREA 3 — PRESUPUESTOS Y DOCUMENTOS

Requisito 14. Composición económica

Incorporar:

Costos directos.

Gastos generales.

Utilidades.

Descuentos.

Imprevistos.

IVA.

Total neto.

Total final.

Definir y documentar el orden y base de cálculo exactos.

No asumir fórmulas sin contrastarlas con el contrato académico y las reglas de negocio.

Requisito 15. Porcentajes

Establecer valores predeterminados configurables.

Permitir modificar los porcentajes en cada presupuesto antes de emitir.

Congelarlos al emitir.

Requisito 16. Estados

Implementar:

Borrador.

Emitido.

Enviado.

Aceptado.

Rechazado.

Vencido.

Incorporar anulación controlada según el requisito 25.

Definir transiciones válidas.

No modificar directamente estados mediante SQL desde el cliente.

Requisito 17. Duplicación

Permitir duplicar un presupuesto como nuevo borrador.

Actualizar precios vigentes.

Conservar intacto el original.

Requisito 18. Revisiones

Corregir presupuestos emitidos mediante nuevas revisiones vinculadas al original.

Conservar documento, importes y datos históricos.

Requisito 19. Vigencia

Establecer 30 días como valor inicial configurable.

Mostrar cotizaciones próximas a vencer.

Controlar vencimiento según reglas documentadas.

Requisito 20. PDF

Permitir seleccionar:

PDF comercial.

PDF técnico detallado.

El documento comercial podrá omitir composiciones internas sensibles.

El documento técnico deberá respetar los permisos del usuario.

Ambos deberán conservar sus versiones emitidas.

Requisito 21. Identidad documental

Incluir:

Logotipo.

Razón social.

RUT de empresa.

Dirección.

Correo.

Teléfono.

Cliente.

Responsable.

Fecha.

Vigencia.

Condiciones comerciales.

Observaciones.

Requisito 22. Exportaciones

Permitir:

PDF.

Excel.

CSV.

Mantener coherencia entre datos filtrados, cantidades, decimales y totales.

Requisito 23. Emisión

Propietario y Cargo Mayor podrán emitir presupuestos.

Jefe de Terreno no podrá emitir presupuestos comerciales.

Requisito 24. Conversión en proyecto

Permitir convertir un presupuesto aceptado en proyecto.

Conservar sus costos originales.

Mantener vínculo entre presupuesto y proyecto.

Evitar conversiones duplicadas accidentales.

Requisito 25. Eliminación

Permitir eliminar únicamente borradores sin dependencias.

Los presupuestos emitidos deberán conservarse.

Permitir anulación autorizada y auditada, sin destruir el PDF ni la información histórica.

ÁREA 4 — PROYECTOS Y CONTROL FINANCIERO

Requisito 26. Asignación de proyectos

Propietario y Cargo Mayor podrán asignar trabajadores a obras.

Permitir que un Jefe de Terreno tenga varios proyectos asignados.

Requisito 27. Estados de proyectos

Planificación.

En ejecución.

Suspendida.

Finalizada.

Cancelada.

Definir las operaciones permitidas en cada estado.

Requisito 28. Gastos

Los gastos registrados por Jefe de Terreno deberán quedar pendientes.

Propietario o Cargo Mayor revisarán y aprobarán.

No sumar al gasto real importes todavía no aprobados.

Definir controles contra aprobaciones indebidas de operaciones propias.

Requisito 29. Comprobantes

Permitir adjuntar fotografías y PDF de:

Boletas.

Facturas.

Comprobantes.

Documentos de respaldo.

Almacenamiento privado.

Acceso restringido por proyecto.

Requisito 30. Compromisos

Permitir:

Crear compromisos.

Registrar pagos parciales.

Consultar saldo pendiente.

Cerrar compromisos.

Conservar historial.

Evitar contabilizar dos veces un pago y su compromiso.

Requisito 31. Distribución presupuestaria

Generar distribución inicial desde los APU del presupuesto aceptado.

Permitir ajustes autorizados y auditados.

Conservar el presupuesto original.

Requisito 32. Alertas financieras

Umbrales iniciales:

80 %.

90 %.

100 %.

Configurables.

Calcular considerando gastos aprobados y compromisos pendientes.

Requisito 33. Sobrecostos

Permitir registrar sobrecostos.

Mostrar déficit real.

Exigir aprobación autorizada.

No ocultar valores negativos.

Requisito 34. Avance físico

Registrar porcentaje de avance por partida.

Permitir observaciones.

Definir una ponderación coherente para calcular avance general.

No inventar porcentajes.

Requisito 35. Bitácora

Permitir observaciones escritas con:

Fecha.

Proyecto.

Trabajador responsable.

Historial.

Requisito 36. Información de Jefe de Terreno

Dentro de sus proyectos asignados podrá consultar:

Presupuesto destinado.

Gastos.

Compromisos.

Saldo disponible.

Avance.

Información operativa.

No podrá consultar márgenes ni utilidades comerciales.

Requisito 37. Cierre de proyectos

Los proyectos finalizados quedarán en solo lectura.

Conservar historial.

Permitir reapertura excepcional, autorizada y auditada.

Requisito 38. Reportes financieros

Incorporar:

Informe de gastos.

Informe de compromisos.

Desviaciones presupuestarias.

Resumen financiero por obra.

No reemplazar los cinco reportes académicos originales.

ÁREA 5 — INTERFAZ Y EXPERIENCIA DE USUARIO

Requisito 39. Diseño

Glassmorphism empresarial premium.

Conservar el diseño actual de SEFEL y corregirlo.

No realizar otro rediseño integral.

Requisito 40. Temas

Claro.

Oscuro.

Automático según Windows.

Todos los componentes deberán respetar el tema activo.

Requisito 41. Menú lateral

Flotante.

Contraíble.

Compacto.

Indicador elástico animado.

Preferencias persistentes.

Navegación por teclado.

El indicador deberá desplazarse fluidamente entre módulos.

Respetar la preferencia de movimiento reducido.

Requisito 42. Dashboard por rol

Crear experiencias diferenciadas:

Propietario:

Indicadores empresariales.

Presupuestos.

Proyectos.

Solicitudes.

Gastos por aprobar.

Seguridad.

Administrador técnico:

Trabajadores.

Solicitudes.

Seguridad.

Sesiones.

Auditoría.

Infraestructura.

Cargo Mayor:

Presupuestos.

Cotizaciones.

Proyectos.

Finanzas.

Gastos pendientes.

Jefe de Terreno:

Mis proyectos.

Avance.

Gastos.

Compromisos.

Saldo disponible.

Bitácora.

Todos los indicadores deben proceder de información real autorizada.

Requisito 43. Notificaciones

Incorporar notificaciones internas sobre:

Solicitudes de registro.

Gastos pendientes.

Aprobaciones.

Rechazos.

Proyectos asignados.

Alertas financieras.

Cotizaciones próximas a vencer.

Cambios importantes.

Filtrar según perfil y proyecto.

Requisito 44. Buscador global

Permitir búsquedas autorizadas en:

Recursos.

Partidas.

APU.

Presupuestos.

Contactos.

Proyectos.

Incorporar accesos rápidos mediante teclado.

No revelar registros prohibidos en resultados, conteos o sugerencias.

Requisito 45. Actualización central

Actualizar automáticamente:

Periódicamente.

Al recuperar el foco.

Después de operaciones.

Al invalidar consultas relacionadas.

Conservar formularios que se están editando.

No afirmar sincronización instantánea si el mecanismo es periódico.

Requisito 46. Formularios

Advertir sobre cambios sin guardar.

Permitir:

Guardar.

Descartar.

Continuar editando.

Requisito 47. Tablas

Incorporar según módulo:

Búsqueda.

Filtros.

Ordenamiento.

Paginación.

Columnas ajustables.

Preferencias guardadas.

Estados vacíos.

Estados de carga.

Manejo de errores.

Requisito 48. Preferencias

Permitir configurar:

Tema.

Tamaño de texto.

Densidad.

Animaciones.

Navegación.

Evitar almacenar datos empresariales sensibles innecesariamente.

Requisito 49. Localización

Español de Chile.

CLP.

RUT.

Formatos nacionales.

Fechas coherentes.

Separadores decimales correctos.

Zona horaria de Chile cuando corresponda.

Requisito 50. Atajos

Incorporar atajos para guardar, buscar, navegar, cerrar diálogos y crear registros según permisos.

Evitar ejecutar acciones destructivas accidentalmente.

Requisito 51. Ayuda

Ayuda contextual.

Explicaciones.

Iconos informativos.

Manual de usuario accesible desde SEFEL.

Requisito 52. Desconexión

Mostrar estado de conexión real.

Intentar reconectar.

Conservar temporalmente formularios.

Bloquear escrituras mientras el servidor no esté disponible.

No crear una base local comercial alternativa.

Requisito 53. Accesibilidad

Contraste adecuado.

Navegación por teclado.

Indicadores de foco.

Texto ajustable.

Movimiento reducido.

Formularios etiquetados.

Mensajes comprensibles.

Requisito 54. Identidad empresarial

Permitir al propietario configurar:

Logotipo.

Razón social.

RUT.

Dirección.

Correo.

Teléfono.

Reflejar la identidad en documentos futuros sin alterar documentos históricos.

ÁREA 6 — INSTALACIÓN Y ACTUALIZACIONES

Requisito 55. Distribución

Generar:

SEFEL.exe.

SEFEL-Setup.exe.

SEFEL-Portable.zip.

Paquete Windows x64 con dependencias.

MANIFEST-SHA256.txt.

No distribuir un EXE aislado que no pueda ejecutarse por falta de dependencias.

Requisito 56. Actualizaciones

Detectar nuevas versiones.

Permitir descargarlas e instalarlas desde SEFEL.

Verificar criptográficamente la firma de actualización.

Proteger las claves privadas.

Requisito 57. Actualizaciones obligatorias

Exigir actualización cuando exista:

Incompatibilidad con backend.

Vulnerabilidad crítica.

Versión mínima obligatoria.

Permitir acceder al proceso de actualización sin quedar atrapado en un bloqueo imposible de resolver.

Requisito 58. Instalador

Instalación sencilla.

Gestionar dependencias, accesos directos y WebView2 cuando corresponda.

Requisito 59. Compatibilidad

Windows 10 y Windows 11 x64, sujetos a compatibilidad y soporte de seguridad.

Probar efectivamente las versiones que se declaren compatibles.

Requisito 60. Entornos

Separar:

Producción estable.

Entorno de pruebas y presentación.

Usar identificadores, servidores, cuentas, bases y configuraciones diferenciados.

Requisito 61. Información de versión

Incorporar sección Acerca de:

Versión.

Fecha de compilación.

Commit.

Versión del backend.

Actualizaciones.

Créditos legítimos.

Requisito 62. Servidor central

El cliente comercial utilizará exclusivamente el servidor HTTPS autorizado.

No permitir que trabajadores cambien libremente la URL.

Requisito 63. Inicio de sesión

Permitir recordar opcionalmente el RUT.

Solicitar nuevamente contraseña al iniciar una nueva sesión.

No guardar contraseñas en localStorage.

Requisito 64. GitHub Releases

Publicar versiones estables.

Mantener notas de cambios.

Destacar la última versión.

Identificar versiones antiguas inseguras o incompatibles.

Requisito 65. Diagnóstico

Permitir generar un informe sanitizado con:

Versión.

Conexión.

Sistema operativo.

Errores relevantes.

Estado técnico.

No incorporar datos personales, tokens, secretos ni contenido empresarial.

Requisito 66. Desinstalación

Eliminar la aplicación.

Permitir eliminar preferencias locales.

No modificar ni eliminar información de MariaDB.

ÁREA 7 — SEGURIDAD E INFRAESTRUCTURA

Requisito 67. Autenticación de dos factores

2FA obligatorio para:

Propietario.

Administrador técnico.

Opcional para:

Cargo Mayor.

Jefe de Terreno.

Utilizar un mecanismo seguro, preferentemente TOTP.

Incorporar códigos de recuperación protegidos.

Evitar bloquear permanentemente al único propietario.

Requisito 68. Inactividad

Tiempo inicial: 15 minutos.

Configurable por el propietario dentro de límites seguros.

Aplicar control efectivo de sesión en backend.

Requisito 69. Sesiones simultáneas

Permitir varias sesiones independientes.

No mezclar sesiones entre trabajadores.

Requisito 70. Administración de sesiones

Permitir consultar:

Sesiones activas.

Último acceso.

Dispositivo cuando esté disponible.

Revocación remota.

No utilizar identificadores invasivos innecesarios.

Requisito 71. Restablecimiento

Generar código temporal de un solo uso.

Establecer expiración.

Al utilizarlo, establecer una contraseña nueva y revocar sesiones anteriores cuando corresponda.

Nunca revelar la contraseña previa.

Requisito 72. Respaldos

Respaldos cada 6 horas.

Objetivo de pérdida máxima de información: 6 horas.

Verificar que los respaldos se ejecuten correctamente.

No declarar cumplido el RPO sin evidencia.

Requisito 73. Retención

Respaldos ordinarios durante 30 días.

Una copia mensual durante 12 meses.

Requisito 74. Destino externo

Mantener respaldos:

En la VPS.

En almacenamiento independiente y cifrado.

No usar GitHub como almacenamiento de respaldos.

Requisito 75. Panel de infraestructura

Mostrar información autorizada sobre:

Backend.

MariaDB.

Disponibilidad.

Almacenamiento.

Certificado HTTPS.

Último respaldo.

Última restauración comprobada.

No convertir este panel en una terminal SSH o consola SQL.

Requisito 76. Auditoría

Retención mínima de 12 meses.

Política configurable.

Acceso restringido.

Requisito 77. Adjuntos

Máximo inicial de 10 MB por archivo.

Aceptar únicamente imágenes y PDF autorizados.

Validar contenido real, no solamente extensión.

Impedir ejecución de archivos.

Proteger rutas y descargas.

Requisito 78. Mantenimiento

Ventanas programadas.

Respaldo previo.

Pruebas.

Migraciones controladas.

Rollback.

Verificación posterior.

Requisito 79. Alertas de seguridad

Notificaciones internas y correo electrónico para incidentes críticos.

Configurar un servicio legítimo de correo.

No inventar entregas de mensajes si el servicio todavía no existe.

Requisito 80. Descarga de respaldos

Exclusivamente el propietario.

Administrador técnico podrá consultar el estado autorizado.

Nunca permitir descargar secretos de infraestructura mediante el cliente.

Requisito 81. Recuperación

Documentar y ensayar periódicamente la recuperación de SEFEL en otra VPS.

Incluir datos, documentos, configuración y dependencias.

Requisito 82. Revisión de seguridad

Ejecutar:

En cada Pull Request.

Periódicamente cada semana.

Utilizar herramientas disponibles como Codex Security o Daybreak cuando estén habilitadas y autorizadas.

Complementar con escaneos locales y revisión manual.

Corregir hallazgos confirmados.

ÁREA 8 — DOCUMENTACIÓN, PRUEBAS Y EVALUACIÓN ACADÉMICA

Requisito 83. Comentarios

Documentar en español las funciones importantes.

Explicar:

Propósito.

Funcionamiento.

Parámetros.

Retorno.

Validaciones.

Seguridad.

Decisiones técnicas.

No comentar cada línea evidente.

Requisito 84. Manual del programador

Manual completo que permita comprender y mantener SEFEL.

Incluir tecnologías, arquitectura, archivos, funciones, API, base de datos, compilación y despliegue.

Requisito 85. Manual de usuario

Manual general y secciones para los cuatro perfiles.

Requisito 86. Diagramas

Incluir:

Arquitectura.

Modelo entidad-relación.

Casos de uso.

Secuencias.

Procesos.

Despliegue.

Generarlos a partir de la implementación real.

Requisito 87. Plan de pruebas

Complementar la planilla original del informe 2, correspondiente al punto 4.1.

No reemplazarla por una planilla nueva si la original está disponible.

Registrar resultados esperados, reales, evidencias y recomendaciones.

Si no está disponible, identificar el bloqueo y preparar material complementario sin inventar su contenido.

Requisito 88. Pruebas por perfil

Probar los cuatro perfiles.

Comprobar operaciones permitidas y accesos prohibidos.

Requisito 89. Pruebas físicas

Utilizar dos computadores reales.

Cuentas independientes.

Misma MariaDB central autorizada de homologación.

Pruebas de concurrencia en entorno aislado.

Requisito 90. Evidencias

Organizar:

Capturas.

Grabaciones.

Resultados.

Commits.

Pruebas.

Evidencia por requisito.

No publicar información sensible.

Requisito 91. Mantenimiento

Plan:

Preventivo.

Correctivo.

Adaptativo.

Perfectivo.

Incluir responsables, frecuencia, procedimiento, herramientas y criterios de éxito.

Requisito 92. Responsabilidades

Mantener un backlog con el responsable A o B por tarea y conservar los identificadores, evidencias, autorías y avances de las fases anteriores.

Requisito 93. Seguimiento

Registro maestro actualizado después de cada fase.

Requisito 94. GitHub

Issues, hitos, ramas, Pull Requests y CI obligatoria.

Requisito 95. Presentación académica

Entorno central separado de producción, con datos profesionales ficticios y cuentas de ensayo.

Requisito 96. Defensa

Preparar:

Presentación.

Guion.

Demostración.

Preguntas técnicas.

Respuestas fundamentadas.

Simulación de defensa.

Exposición coherente de las áreas y contribuciones históricas.

Requisito 97. Prioridad académica

Completar primero el alcance académico obligatorio.

Después incorporar ampliaciones aprobadas por fases.

No eliminar ni olvidar ninguna de las 100 decisiones.

Requisito 98. Alcance futuro

Sistema especializado en APU, presupuestos, proyectos y control de costos de construcción.

Requisito 99. Control de agentes

Todos los agentes deberán respetar la especificación maestra, ejecutar pruebas, optimizar tokens y registrar evidencias.

Requisito 100. Finalización

Una versión solamente se considerará terminada cuando:

Cumpla sus requisitos asignados.

Supere pruebas.

Tenga documentación actualizada.

Cuente con evidencia de aceptación.

No mantenga bloqueos críticos.

Sea reproducible.

PARTE IV — MATRIZ DE PERMISOS Y EXPERIENCIA MULTIUSUARIO

9. Propietario

Debe tener acceso empresarial y administrativo completo.

Recursos.

Partidas.

APU.

Presupuestos.

Proyectos.

Contactos.

Reportes.

Finanzas.

Administración.

Seguridad.

Configuración.

Respaldos autorizados.

Identidad empresarial.

Será la cuenta real inicial.

Protegerla contra eliminación, desactivación accidental y escalamiento ilegítimo.

10. Administrador técnico

Gestionará:

Solicitudes.

Trabajadores.

Perfiles comerciales autorizados.

Seguridad.

Sesiones.

Auditoría.

Diagnóstico.

Estado de respaldos.

No tendrá acceso comercial por defecto.

No podrá elevar sus propios privilegios.

Solamente el propietario gestionará cuentas administrativas técnicas.

11. Cargo Mayor

Gestionará:

Catálogo.

Proveedores.

APU.

Partidas.

Presupuestos.

Contactos.

Proyectos.

Finanzas.

Reportes.

Asignaciones.

Aprobación de gastos.

Sin acceso a funciones administrativas de seguridad, salvo autorización expresamente contemplada.

12. Jefe de Terreno

Podrá consultar el catálogo autorizado.

Dentro de sus proyectos asignados:

Consultar información operativa.

Registrar gastos.

Adjuntar comprobantes.

Consultar compromisos.

Registrar avance físico.

Registrar bitácora.

Consultar saldo disponible.

Consultar reportes operativos autorizados.

No tendrá acceso a:

Proyectos ajenos.

Utilidades.

Márgenes comerciales.

Administración.

Seguridad.

Respaldos.

Emisión comercial.

Modificación del catálogo.

13. Seguridad de autorización

Aplicar permisos en cada endpoint, método RPC, consulta, operación y documento.

Probar accesos directos a la API.

Prevenir IDOR y BOLA.

No confiar en identificadores, roles o parámetros enviados por el cliente.

Verificar también:

Cambios de rol durante sesiones activas.

Revocación de asignaciones.

Acceso a URLs directas.

Exportaciones.

Descargas.

Caché.

Buscador.

Notificaciones.

Contadores.

Dashboard.

La información prohibida no deberá llegar al cliente.

PARTE V — REPOBLACIÓN PROFESIONAL DE MARIADB

14. Fuente única de información

Todos los perfiles deberán trabajar sobre una misma base central de su entorno.

No crear una base diferente por trabajador.

No duplicar catálogos por rol.

Los permisos determinarán qué puede consultar y modificar cada persona.

Si Cargo Mayor actualiza un recurso, los perfiles autorizados deberán obtener posteriormente el precio actualizado.

15. Catálogo inicial

Revisar el catálogo preparado anteriormente de 17 recursos y cinco partidas.

Comprobar si fue cargado realmente.

No considerar suficiente un mensaje de éxito.

Verificar registros, integridad y relaciones desde backend y cliente.

Preparar un catálogo representativo, tomando como referencia:

60 materiales.

15 especialidades de mano de obra.

15 equipos.

20 herramientas.

Total orientativo: 110 recursos.

30 partidas constructivas.

40 APU.

Estas cantidades son orientativas.

Priorizar coherencia y calidad.

Incluir recursos relacionados con:

Hormigón.

Cemento.

Áridos.

Acero.

Albañilería.

Excavación.

Moldajes.

Terminaciones.

Estructuras metálicas.

Instalaciones.

Pinturas.

Pavimentos.

Equipos.

Herramientas.

Especialidades de mano de obra.

Utilizar unidades correctas.

Mantener las cuatro categorías originales.

Incorporar APU reutilizables y partidas con múltiples APU y factores.

16. Datos de presentación

Preparar una población académica profesional que contemple orientativamente:

10 clientes ficticios.

15 proveedores de presentación.

15 presupuestos.

8 proyectos.

Los cuatro perfiles.

Proyectos asignados.

Gastos pendientes.

Gastos aprobados.

Compromisos con pagos parciales.

Proyectos con déficit.

Proyectos finalizados.

Solicitudes de registro.

Historiales coherentes.

Todos los perfiles deberán encontrar información acorde a sus permisos.

No dejar al administrador o Jefe de Terreno con pantallas artificialmente vacías cuando corresponda disponer de información autorizada.

No incluir nombres como DEMO, TEST, asdasdasd, AAAA o Lorem ipsum en los registros visibles.

Identificar claramente el entorno académico mediante la aplicación o configuración, sin llenar todos los registros con la palabra DEMO.

No utilizar datos personales reales para escenarios ficticios.

17. Producción comercial

Mantener:

Un propietario inicial real.

Catálogos técnicos autorizados.

Precios referenciales debidamente identificados.

Trabajadores reales aprobados.

Datos empresariales reales.

No cargar clientes, movimientos financieros, presupuestos o proyectos ficticios en producción.

18. Códigos institucionales

Conservar códigos automáticos generados por el servidor.

Ejemplos:

REC-000001.

PAR-000001.

APU-000001.

PRE-000001.

PRO-000001.

CLI-000001.

Garantizar unicidad bajo concurrencia.

No depender exclusivamente de cálculos del frontend.

PARTE VI — CORRECCIONES VISUALES DEFINITIVAS

19. Conservar el diseño actual

Aprovechar lo mejor de las implementaciones anteriores de Antigravity y Codex.

Conservar:

Navegación flotante.

Indicador elástico.

Glassmorphism.

Transiciones.

Tablas compactas.

Dashboard empresarial.

Logo institucional.

Temas.

No iniciar una nueva propuesta experimental.

20. Resolver los errores observados

Corregir especialmente:

Nombres de APU casi invisibles en tema claro.

Colores blancos sobre fondos claros.

Fondos claros incompatibles con tema oscuro.

Selectores excesivamente oscuros en tema claro.

Etiquetas de gráficos recortadas.

Leyendas poco legibles.

Categorías con colores indistinguibles.

Importes partidos en varias líneas.

Códigos y textos desbordados.

Exceso de sombras.

Colores rosados o rojos excesivos.

Espacios vacíos innecesarios.

Jerarquía tipográfica deficiente.

Exceso de negritas.

Uso innecesario de tipografía monoespaciada.

Modales visualmente inconsistentes.

Indicadores inventados.

Ceros decimales innecesarios.

Revisar específicamente:

APUPage.tsx.

ReportsPage.tsx.

DashboardPage.tsx.

ResourcesPage.tsx.

ItemsPage.tsx.

BudgetsPage.tsx.

ProjectsPage.tsx.

ContactsPage.tsx.

AdminPage.tsx.

WorkersPanel.tsx.

SettingsPage.tsx.

LoginPage.tsx.

RegistrationForm.tsx.

GlassChart.tsx.

GlassSelect.

ElasticIndicator.

money.ts.

CSS y tokens de tema.

No utilizar colores fijos incompatibles con ambos temas.

21. Gráficos

Todos los gráficos deben representar datos reales.

Garantizar:

Leyendas legibles.

Colores semánticos consistentes.

Valores correctos.

Porcentajes correctos.

Estados vacíos.

Fechas ordenadas.

Categorías distinguibles.

Adaptación a ambos temas.

Buen comportamiento con registros largos.

No generar métricas decorativas falsas.

22. Bloq Mayús y Bloq Num

Mantener ambos indicadores en login y registro.

Comprobar el estado físico real de Windows.

Actualizar al recuperar el foco.

No registrar pulsaciones ni instalar mecanismos de vigilancia.

Probar manualmente ambos estados cuando A o B estén presentes.

23. Validación visual nativa

Ejecutar el cliente Windows real.

Comprobar:

1280 × 800.

1366 × 768.

1920 × 1080.

Escala Windows 100 %.

Escala Windows 125 %.

Tema claro.

Tema oscuro.

Tema automático.

Los cuatro perfiles.

Revisar todos los módulos y diálogos.

No sustituir esta aceptación exclusivamente por capturas en Chrome.

PARTE VII — CONTRATO ECONÓMICO Y CONCURRENCIA

24. Precisión D-01

Mantener:

Precios de recursos: entre 2 y 4 decimales.

Costos unitarios: entre 2 y 16 decimales.

Cubicaciones: hasta 4 decimales.

Consumos: hasta 6 decimales.

Factores: hasta 6 decimales.

Totales finales: 2 decimales.

Redondeo: ROUND_HALF_UP.

Eliminar ceros finales innecesarios de cantidades, consumos y factores únicamente en su representación visual.

No perder precisión almacenada.

No confundir ROUND_HALF_UP con redondeo bancario HALF_EVEN.

No utilizar float como autoridad de cálculos económicos.

Ejecutar el caso:

Precio: 0,0049.

Consumo: 1,000001.

Factor: 1,000001.

Costo unitario exacto:

0,0049000098000049.

Cantidad: 100.

Subtotal exacto:

0,49000098000049.

Subtotal final esperado:

$0,49.

Verificar MariaDB, Python, frontend, ejecutable, Excel, CSV y PDF.

25. Caso académico obligatorio

Utilizar:

Acero: 5 kg × $2.000 = $10.000.

Soldador: 0,5 h × $16.000 = $8.000.

Equipo: 0,25 h × $16.000 = $4.000.

Costo unitario directo:

$22.000,00.

Cubicación:

2,5 m².

Total directo:

$55.000,00.

Para esta prueba, establecer en cero los recargos e impuestos adicionales o desactivarlos conforme al contrato de cálculo.

Emitir presupuesto.

Recuperar PDF y calcular SHA-256.

Cambiar el precio maestro del acero a $3.000.

Resultado esperado:

Nuevo costo unitario vigente: $27.000,00.

Presupuesto histórico: $55.000,00.

PDF emitido: mismos bytes.

SHA-256 histórico: idéntico.

No ejecutar pruebas destructivas en producción.

26. Concurrencia H09

Mantener y verificar concurrencia optimista por presupuesto.

Utilizar:

X-SEFEL-Budget-Revision.

If-Match.

HTTP 409.

Comprobar:

Dos usuarios editando el mismo presupuesto.

Conservación de la revisión original.

Rechazo de escrituras obsoletas.

Conservación de cambios locales.

Reconciliación explícita.

Respuestas fuera de orden.

Emisión simultánea.

Edición de cubicaciones.

Independencia entre presupuestos distintos.

Revisiones faltantes o inválidas.

No solucionar conflictos sobrescribiendo automáticamente cambios del otro usuario.

Ejecutar pruebas sobre MariaDB aislada con dos clientes nativos independientes.

No considerar suficientes solicitudes Python para acreditar la experiencia de escritorio.

PARTE VIII — REPORTES Y FLUJO ACADÉMICO

27. Cinco reportes originales obligatorios

Conservar:

Catálogo de Recursos e Insumos.

Catálogo de Partidas Constructivas.

Composición y Rendimiento de APU.

Presupuesto Detallado y Cubicaciones.

Resumen Ejecutivo de Presupuestos.

Agregar los reportes financieros aprobados como complemento.

No reemplazar los originales.

28. Flujo empresarial completo

Acreditar:

Recursos → APU → Partidas → Presupuesto → Emisión → Envío → Aceptación → Proyecto → Ejecución → Control financiero → Cierre.

Comprobar la trazabilidad de todas las relaciones.

PARTE IX — SEGURIDAD DEFINITIVA Y LIMPIEZA

29. Seguridad del repositorio público

Utilizar herramientas apropiadas:

Gitleaks.

TruffleHog cuando esté disponible.

Auditoría de dependencias Python.

Auditoría npm.

Auditoría Rust.

Codex Security o Daybreak cuando estén habilitados.

Análisis estático.

Revisión manual de autorización.

Escanear árbol actual e historial pertinente.

Revisar:

Contraseñas.

Tokens.

Claves SSH.

Archivos .env.

Configuraciones.

Bases SQLite.

Bases de sesiones.

Respaldos.

Archivos SQL con datos privados.

Credenciales MariaDB.

Certificados privados.

Claves de firma.

Registros.

Releases.

Artefactos.

No enviar datos sensibles a servicios externos.

No mostrar valores de secretos detectados.

30. Repositorio anterior

El repositorio histórico debe conservarse como referencia cuando corresponda.

Sin embargo, se reportó la existencia histórica de archivos SQLite, incluyendo sesiones.

Verificar la exposición.

Ejecutar las operaciones autorizadas para:

Revocar tokens expuestos.

Invalidar sesiones.

Rotar credenciales.

Retirar accesos antiguos.

Sanear artefactos.

Sanear historial cuando exista autorización.

No asumir que borrar archivos en el último commit elimina su exposición histórica.

Solicitar autorización específica antes de cualquier reescritura remota.

No eliminar el repositorio anterior sin autorización específica.

No garantizar la eliminación de clones, forks, cachés o copias externas.

31. Limpieza institucional

Eliminar restos de denominaciones experimentales de la identidad del producto:

Clean.

Codex UI.

Atelier.

Antigravity UI.

Prototipo.

Nombres de experimentos.

Revisar nombres de archivos y clases CSS como codex-ui.css, codex-sidebar y atelier-apu.

Renombrar cuidadosamente cuando corresponda.

No romper imports, estilos o funcionamiento.

Eliminar:

Imágenes innecesarias.

Logos duplicados que no se utilizan.

Capturas obsoletas.

Artefactos de compilación versionados.

Archivos temporales.

Prompts históricos innecesarios.

Documentos redundantes.

Conservar:

Logo legítimo.

Iconos necesarios.

Licencias.

Créditos.

Evidencias académicas pertinentes.

Trazabilidad.

Declaraciones de uso de IA exigidas por la institución.

No ocultar fraudulentamente contribuciones ni falsificar la autoría del trabajo.

32. Seguridad de aplicación

Revisar:

Autenticación.

Autorización.

RBAC.

Restricciones por proyecto.

Sesiones.

Fuerza bruta.

Rate limiting.

Inyección SQL.

XSS.

CSP.

Permisos Tauri.

Rutas de archivos.

Validación de PDF e imágenes.

Exportaciones.

Escalamiento de privilegios.

Enumeración de cuentas.

Datos personales.

Dependencias.

Evaluar Argon2id y la migración segura de los hashes existentes PBKDF2-HMAC-SHA256, sin invalidar cuentas legítimas.

No reducir los controles actuales.

PARTE X — VPS, MARIADB Y PRODUCCIÓN

33. Verificar infraestructura actual

La VPS ya fue reportada como operativa mediante HTTPS.

Verificar:

Host autorizado.

Sistema operativo.

Backend.

Proxy inverso.

TLS.

Certificado.

MariaDB.

Usuarios de servicio.

Firewall.

Puertos.

Procesos.

Servicios persistentes.

Inicio automático.

Espacio disponible.

Logs.

Configuración privada.

No asumir que un endpoint de salud demuestra que todos los módulos funcionan.

No modificar otros servicios alojados en la VPS.

No reiniciar toda la VPS innecesariamente.

34. Conexión central definitiva

La arquitectura comercial será:

SEFEL Windows → HTTPS → Proxy inverso → FastAPI → MariaDB.

El cliente comercial no dependerá de:

SQLite comercial local.

FastAPI local.

Localhost.

Node.js.

Python.

Rust.

Git.

MariaDB instalada en el computador del trabajador.

Utilizar transporte nativo Tauri cuando corresponda.

No desactivar TLS.

No aceptar certificados inválidos.

Mantener el origen HTTPS autorizado alineado en Vite, CSP y capacidades Tauri.

35. Restauración completa

Resolver definitivamente el problema pendiente de respaldos.

Distinguir:

Exportación empresarial.

Snapshot del dominio.

Respaldo nativo completo de MariaDB.

Respaldo de configuración.

Respaldo de documentos.

Un snapshot SQLite no sustituye el respaldo completo del servidor.

Respaldar y comprobar:

Tablas.

Registros.

Índices.

Claves.

Restricciones.

Disparadores.

Vistas.

Procedimientos.

Funciones.

Eventos.

Migraciones.

Usuarios y grants necesarios.

Documentos privados.

Configuración de servicio.

Revisar DEFINER y permisos durante restauración.

No eliminar triggers para obtener una restauración aparentemente exitosa.

Restaurar en un destino aislado.

Comparar estructura, registros, usuarios, integridad, importes y documentos históricos.

Medir tiempos reales.

Definir RTO objetivo y distinguirlo del resultado medido.

36. Respaldos automáticos

Configurar cada 6 horas.

Implementar retención aprobada.

Configurar destino externo cifrado.

Verificar integridad.

Generar SHA-256.

Gestionar almacenamiento.

Notificar fallos.

Probar restauración completa.

Las credenciales de respaldo y claves de cifrado deberán mantenerse fuera de GitHub.

37. Eliminar la base anterior

Quiero retirar definitivamente la base anterior de SEFEL.

No mantener dos bases comerciales activas.

Antes de eliminar:

Identificar esquema antiguo exacto.

Identificar esquema nuevo exacto.

Comprobar destino del backend.

Verificar que ningún servicio legítimo utiliza el esquema antiguo.

Generar respaldo privado.

Restaurarlo en aislamiento.

Comprobar triggers y datos.

Verificar funcionamiento de la nueva instalación.

Presentar los nombres exactos de ambos esquemas.

Solicitar confirmación irreversible.

Después de recibir confirmación, eliminar exclusivamente el esquema antiguo de SEFEL.

No eliminar otras bases.

No eliminar toda MariaDB.

No eliminar configuraciones ajenas.

Conservar el respaldo privado según la retención aprobada.

PARTE XI — HOMOLOGACIÓN Y PRUEBAS

38. Pruebas automatizadas

Ejecutar y ampliar:

Pytest o unittest según suite existente.

Integración MariaDB.

Pruebas de autenticación.

Pruebas de registro.

Pruebas de permisos.

Pruebas de asignaciones.

Pruebas económicas.

Pruebas de concurrencia.

Pruebas de PDF.

Pruebas de recuperación.

Vitest.

TypeScript.

ESLint.

Pruebas Rust.

Playwright.

Regresión visual.

Build de producción.

Build de staging.

No inventar conteos de pruebas.

Registrar aprobadas, fallidas y omitidas.

Justificar cualquier omisión.

39. Prueba real desde dos computadores

Coordinar las áreas de frontend y backend dentro del backlog unificado.

Preparar dos computadores Windows.

Instalar la versión correspondiente.

Utilizar cuentas independientes.

Conectar ambos al mismo entorno central autorizado.

Comprobar:

Instalación.

Inicio de sesión.

Registro.

Aprobación.

Roles.

Recursos.

Partidas.

APU.

Presupuestos.

Proyectos.

Reportes.

Actualización de datos.

Concurrencia.

Revocación de sesiones.

Desconexión.

Reconexión.

Ejecutar pruebas de escritura y concurrencia en homologación aislada.

Realizar únicamente comprobaciones comerciales autorizadas en producción.

No afirmar que dos instancias en un mismo computador equivalen a dos computadores físicos.

40. Pruebas por rol

Crear una matriz de aceptación para:

Propietario.

Administrador técnico.

Cargo Mayor.

Jefe de Terreno.

Comprobar operaciones permitidas y prohibidas.

Utilizar al menos dos proyectos diferentes para verificar aislamiento de asignaciones.

Probar que Jefe de Terreno no acceda al proyecto ajeno ni mediante API directa, exportaciones o documentos.

41. Pruebas de rendimiento

Medir:

Inicio del ejecutable.

Inicio de sesión.

Carga de dashboard.

Listados.

Búsquedas.

APU.

Presupuestos.

Emisión.

PDF.

Reportes.

Consultas MariaDB.

Consumo razonable de recursos.

Utilizar volúmenes representativos.

No inventar métricas.

PARTE XII — COMPILACIÓN Y DISTRIBUCIÓN PÚBLICA

42. Compilación definitiva

Compilar desde un commit conocido y limpio.

Verificar:

Metadatos.

Nombre institucional.

Versión.

Icono.

Identificador.

Origen HTTPS.

Dependencias.

Instalador NSIS.

WebView2Loader.dll cuando corresponda.

WebView2 Runtime.

Ejecución en carpeta limpia.

Instalación.

Actualización.

Desinstalación.

Portable.

No desactivar Defender o SmartScreen.

No instalar certificados raíz autofirmados para aparentar confianza comercial.

Distinguir la firma del mecanismo de actualización de la firma Authenticode comercial.

43. GitHub Releases

Una vez superados los criterios de aceptación correspondientes, publicar la versión estable.

Repositorio:

https://github.com/bastiiiuuu/SEFEL/releases

Incluir:

SEFEL-Setup.exe.

SEFEL-Portable.zip.

SEFEL-Windows-x64.zip o paquete equivalente con ejecutable y dependencias.

MANIFEST-SHA256.txt.

Manual de usuario.

Notas de versión.

Requisitos de instalación.

Commit.

Limitaciones conocidas.

No versionar binarios dentro del árbol de código fuente.

No publicar una compilación incompatible con el backend.

Verificar que un trabajador sin acceso especial al repositorio pueda descargar los archivos públicos.

Proteger las claves de firma y credenciales de publicación.

Publicar personalmente mediante los accesos autorizados.

PARTE XIII — DOCUMENTACIÓN Y DEFENSA

44. Manual del programador

Crear un manual que explique:

Arquitectura general.

Justificación de tecnologías.

Estructura de carpetas.

Frontend.

Backend.

Rust.

API.

Autenticación.

RUT.

Roles.

Sesiones.

APU.

Partidas.

Presupuestos.

Proyectos.

Cálculos.

Concurrencia.

MariaDB.

Migraciones.

Seguridad.

PDF.

VPS.

Despliegue.

Respaldos.

Restauración.

Compilación.

Pruebas.

Incorporar referencias concretas al código.

Debe permitir comprender y defender el funcionamiento.

45. Modelo de datos

Actualizar:

Modelo entidad-relación.

Diccionario de datos.

Tablas.

Campos.

Tipos.

Claves.

Cardinalidades.

Restricciones.

Normalización.

Índices.

Disparadores.

Justificar decisiones de diseño.

No documentar tablas inexistentes como implementadas.

46. Plan de pruebas académico

Localizar la planilla original del informe 2.

Complementarla con:

Casos.

Precondiciones.

Pasos.

Datos.

Resultado esperado.

Resultado obtenido.

Estado.

Evidencia.

Incidencia.

Recomendación.

Responsable.

No reemplazar la planilla original.

47. Rúbricas

Localizar y revisar el archivo oficial de rúbricas y fechas.

Construir una matriz de trazabilidad para los 23 indicadores de las dos evaluaciones.

Primera evaluación:

Interfaz ajustada al negocio.

Estética.

Estructura de base de datos.

Normalización.

Seguridad.

Colaboración.

Configuración del entorno.

Documentación de implementación.

Cobertura de pruebas.

Ejecución del protocolo.

Validación.

Resultados esperados y reales.

Recomendaciones.

Respuestas a preguntas.

Informe final.

Segunda evaluación:

Documentación final y valor.

Demostración funcional.

Normas y estándares aplicables.

Plan de mantenimiento.

Presentación.

Resultados.

Exposición oral.

Defensa.

Contrastar los indicadores y ponderaciones contra los documentos originales.

No inventar calificaciones.

No afirmar cumplimiento de normas o certificaciones no acreditadas.

48. Plan de mantenimiento

Incluir:

Actividad.

Tipo de mantenimiento.

Responsable.

Frecuencia.

Procedimiento.

Dependencias.

Herramientas.

Evidencia.

Riesgos.

Criterios de éxito.

Contingencia.

Escalamiento.

Incorporar mantenimiento de frontend, backend, MariaDB, VPS, certificados, respaldos, dependencias, instalaciones Windows y documentación.

49. Defensa

Preparar materiales para ambos desarrolladores.

Incluir preguntas sobre:

Por qué Tauri.

Por qué React.

Por qué FastAPI.

Por qué MariaDB.

Normalización.

Seguridad.

Sesiones.

RUT.

Roles.

Concurrencia.

Decimal.

PDF inmutable.

Respaldos.

Restauración.

Git.

CI.

Pruebas.

Limitaciones.

Mejoras futuras.

Explicar únicamente lo que realmente existe.

No inventar resultados.

PARTE XIV — PLAN DE EJECUCIÓN OBLIGATORIO

50. Fase 0 — Auditoría y control

Verificar repositorio actual.

Revisar código y cambios locales.

Contener exposiciones críticas.

Consolidar los 100 requisitos.

Actualizar documentos.

Crear hitos e Issues.

Organizar ramas.

Resolver Backend CI.

Establecer línea base estable.

51. Fase 1 — Estabilización y seguridad central

Verificar VPS.

Verificar MariaDB.

Resolver restauración completa.

Verificar credenciales.

Configurar respaldos.

Eliminar accesos antiguos.

Acreditar TLS.

Corregir vulnerabilidades críticas.

Establecer condiciones de aceptación comercial.

52. Fase 2 — Identidad y permisos

Registro sin invitaciones.

Aprobación manual.

RUT.

Propietario.

Cuatro perfiles.

Restablecimiento.

Sesiones.

2FA administrativo.

Asignaciones.

Restricciones por proyecto.

Pruebas de autorización.

53. Fase 3 — Núcleo académico y catálogo

Repoblación.

Recursos.

Partidas.

APU.

Presupuestos.

Cubicaciones.

Cinco reportes.

PDF.

D-01.

H09.

Correcciones funcionales.

54. Fase 4 — Interfaz y homologación

Correcciones visuales.

Temas.

Menús por rol.

Dashboard por rol.

Accesibilidad.

Bloq Mayús.

Bloq Num.

Pruebas nativas.

Dos computadores.

Matriz de aceptación.

55. Fase 5 — Entrega académica

Manuales.

Diagramas.

Plan de pruebas original complementado.

Evidencias.

Rúbricas.

Plan de mantenimiento.

Presentación.

Guion.

Defensa.

Proteger esta entrega frente a ampliaciones innecesarias.

56. Fase 6 — Ampliaciones empresariales

Implementar progresivamente los requisitos aprobados que todavía no formen parte del núcleo obligatorio:

Historial avanzado de precios.

Comparación de proveedores.

Importación Excel y CSV.

Presupuestos ampliados.

Revisiones.

Vigencia.

PDF comerciales y técnicos.

Gestión ampliada de obras.

Gastos pendientes.

Comprobantes.

Pagos parciales.

Avance físico.

Bitácora.

Reportes financieros.

No abandonar estas funcionalidades.

Mantenerlas registradas con sus prioridades y criterios de aceptación.

57. Fase 7 — Productividad y evolución

Notificaciones.

Buscador global.

Atajos.

Preferencias avanzadas.

Actualizaciones firmadas.

Alertas de seguridad por correo.

Panel de infraestructura ampliado.

Diagnósticos.

Mejoras restantes.

58. Fase 8 — Publicación y cierre

Verificación final de seguridad.

CI completa.

Compilación reproducible.

Pruebas físicas.

GitHub Releases.

Verificación de descargas.

Estado de producción.

Confirmación de restauración.

Retirada de base anterior autorizada.

Documentación final.

Informe de aceptación.

Puedes publicar una versión académica o comercial intermedia cuando cumpla sus criterios específicos, identificando claramente qué requisitos quedan para versiones posteriores.

No declarar cumplidas las 100 decisiones si todavía existen ampliaciones pendientes.

PARTE XV — OPTIMIZACIÓN DE TOKENS Y CONTINUIDAD

59. Ahorro de tokens obligatorio

Leer AGENTS.md, TOKENSAVER.md y .tokensaver/ cuando existan.

Utilizar RTK y las herramientas, plugins y skills pertinentes disponibles.

Buscar antes de leer archivos completos.

Inspeccionar únicamente las secciones relevantes.

Priorizar:

git status.

git diff.

git log.

Búsqueda de símbolos.

Resúmenes de pruebas.

Logs filtrados.

Archivos modificados.

Contratos.

Evidencias compactas.

No releer repetidamente todo el repositorio.

No imprimir cientos de líneas de logs si existe un error concreto.

No generar documentación duplicada.

No repetir análisis ya acreditados sin motivo.

Ejecutar nuevamente las pruebas afectadas por cambios.

Mantener evidencia persistente y compacta.

No sacrificar seguridad, pruebas o calidad para ahorrar tokens.

60. Continuidad entre sesiones

Si se agota el contexto o cambia el agente:

Actualizar PROGRESS.md.

Registrar el commit.

Registrar cambios pendientes.

Registrar pruebas.

Registrar bloqueos.

Registrar el siguiente paso exacto.

Actualizar REQUIREMENTS-MATRIX.md.

Conservar evidencias.

El siguiente agente deberá poder continuar sin volver a solicitar todo el contexto.

No reconstruir SEFEL por pérdida de contexto.

PARTE XVI — AUTORIZACIÓN Y LÍMITES

61. Operaciones que debes realizar personalmente

Mediante los accesos autorizados:

Inspeccionar código.

Corregir errores.

Implementar requisitos.

Actualizar documentación.

Ejecutar pruebas.

Crear ramas.

Crear commits.

Crear Issues.

Crear Pull Requests.

Configurar GitHub.

Publicar cambios.

Compilar ejecutables.

Preparar instaladores.

Verificar VPS.

Configurar servicios de SEFEL.

Ejecutar migraciones autorizadas.

Preparar respaldos.

Ensayar restauraciones.

Publicar Releases.

Generar evidencias.

No delegar manualmente a A o B operaciones técnicas que puedas ejecutar de manera segura.

No detener todo el proyecto por un bloqueo aislado.

Continuar con tareas independientes mientras exista un bloqueo real.

62. Intervenciones humanas necesarias

Solicitar intervención únicamente cuando corresponda:

Introducción privada de contraseñas.

Autenticación de GitHub o SSH.

Alta del propietario.

Configuración inicial de 2FA.

Custodia de claves privadas.

Pruebas físicas.

Verificación de identidad real.

Contratación de almacenamiento o servicios externos.

Confirmación del esquema antiguo que se eliminará.

Reescritura irreversible de historial remoto.

Operaciones destructivas expresamente identificadas.

No solicitar secretos dentro del chat.

No guardar contraseñas o claves en scripts, archivos temporales, logs o repositorios.

PARTE XVII — CRITERIOS DE ACEPTACIÓN FINAL

63. Entrega verificable

Para cada fase entregar:

Objetivo.

Requisitos cubiertos.

Archivos modificados.

Commits.

Pull Requests.

Migraciones.

Pruebas ejecutadas.

Resultados.

Evidencias.

Problemas resueltos.

Problemas pendientes.

Bloqueos.

Siguiente fase.

64. Informe definitivo

Al terminar, entregar un informe consolidado con:

Estado de las 100 decisiones.

Requisitos originales acreditados.

Funcionalidades nuevas implementadas.

Funcionalidades pendientes.

Estado de GitHub.

Ramas.

Commits.

Pull Requests.

Issues.

GitHub Actions.

Seguridad.

VPS.

MariaDB.

Respaldos.

Restauración.

Estado de base anterior.

Roles.

Pruebas físicas.

H09.

D-01.

Evidencias visuales.

Manuales.

Rúbricas.

Plan de mantenimiento.

Release.

URL de descarga.

Ubicación de instaladores.

SHA-256.

Limitaciones.

Próximas versiones, si corresponde.

No asignar porcentajes de avance arbitrarios.

Calcular el avance mediante requisitos efectivamente acreditados.

INSTRUCCIÓN FINAL

Este es el prompt maestro oficial de SEFEL.

Reemplaza las instrucciones anteriores que sean contradictorias, especialmente aquellas relacionadas con:

Repositorio privado.

Registro mediante invitaciones.

Autorización previa de RUT.

Proyectos visibles para todos los trabajadores.

Separación operativa innecesaria entre áreas.

Nuevas reconstrucciones desde cero.

Identidades experimentales.

Conserva los requisitos anteriores que no contradigan esta especificación.

El equipo coordina la integración de frontend y backend mediante GitHub y API-CONTRACT.md. Ante una dependencia pendiente, continúa con trabajo independiente.

Quiero un sistema empresarial real, centralizado, seguro, profesional, instalable y mantenible.

Quiero que el propietario gestione los trabajadores y apruebe las solicitudes de registro.

Quiero que cada perfil consulte exclusivamente la información que le corresponde.

Quiero que la repoblación central sea visible para todos los perfiles autorizados.

Quiero que GitHub permanezca público para descargar el instalador.

Quiero que la VPS funcione de manera persistente.

Quiero que MariaDB pueda recuperarse completamente.

Quiero que se eliminen las exposiciones históricas de credenciales y los restos innecesarios del proyecto.

Quiero conservar el diseño glassmorphism empresarial y corregir sus defectos.

Quiero que las 100 decisiones se mantengan como fuente única de verdad.

Quiero cumplir las rúbricas y que ambos desarrolladores comprendan el código y puedan defenderlo.

No vuelvas a empezar.

No generes otro prototipo.

No te limites a realizar una auditoría.

No declares terminado algo que no has probado.

Comienza verificando el estado actual, consolida la especificación maestra y ejecuta las fases en su orden de dependencia.

Completa primero el alcance académico obligatorio y los controles críticos de seguridad. Continúa posteriormente con todas las ampliaciones aprobadas, manteniendo una trazabilidad permanente.

Utiliza los accesos autorizados, ejecuta personalmente las operaciones técnicas posibles y solicita únicamente las intervenciones humanas indispensables.

Mantén el proyecto funcionando durante su evolución.

El objetivo final es entregar SEFEL Ingeniería y Construcción como una aplicación empresarial definitiva de la cual podamos demostrar su funcionamiento, seguridad, calidad y capacidad de mantenimiento.
## Decisiones vigentes del 3 de diciembre de 2026

- SEFEL es un producto empresarial único. El alcance académico es un piso de aceptación, no un límite comercial. Las mejoras de monitoreo, comparación de precios y automatización pertenecen al mismo producto y usan la misma identidad comercial. Los entornos aislados son de prueba y no se distribuyen al cliente como productos alternativos.
- El propietario conserva la responsabilidad final y los roles técnicos A y B se distribuyen según [AGENTS.md](AGENTS.md). Se conservan íntegros los avances y atribuciones de las fases anteriores. Los requisitos 92–94, 99 y 100 se siguen en [TASKS.md](TASKS.md). La ventana objetivo histórica del 7 al 13 de diciembre priorizó seguridad, integridad y conexión. Los pendientes conservan su alcance posterior.
- Requisitos 07, 10 y 12. Evolucionar el comparador a partir de `backend/src/sodimac_reference.py` con muestras identificadas. Registrar SKU, vendedor, presentación, unidad, fuente, fecha, precio publicado, variaciones y estado. Calcular neto e IVA solo cuando el dato lo permita. Validar conversión y analizar impacto sin actualizar costos aprobados ni emitidos. Conservar importación Excel/CSV y edición manual como alternativas. La automatización externa permanece desactivada hasta confirmar condiciones y autorización, sin evasión de límites ni controles.
- Requisitos 65, 75, 78 y 79. Integrar el monitoreo en Administración con permisos de servidor y mínimo privilegio. El desarrollador prepara lógica y contrato local, integra y homologa métricas reales de API, MariaDB, sistema, latencia, sesiones, fallos, TLS, respaldos y actualización de precios. Cada métrica no disponible debe indicarlo.
- Requisitos 55–66. Solo se publica una versión oficial tras autorización y homologación. La versión oficial exige identidad de instalación estable, manifestación de compatibilidad cliente-servidor, SHA-256, homologación en Windows y rollback. Firma y actualizaciones se acreditan con sus controles reales antes de habilitarlas.
