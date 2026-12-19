# Cliente Android de SEFEL

El proyecto Android utiliza el mismo cliente y la misma API HTTPS que Windows. No incluye una base de datos ni un servidor adicionales.

## Compilación de desarrollo

Se necesitan JDK, Android SDK y NDK, el destino Rust `aarch64-linux-android` y las herramientas nativas del equipo. En Windows, Tauri requiere que el sistema permita crear los enlaces simbólicos utilizados durante el empaquetado.

Si hay varias instalaciones de Rust, comprueba que `cargo` y `rustc` pertenezcan a la misma cadena de herramientas y que el destino Android esté instalado en ella (`rustup target list --installed`). En Windows, la cadena GNU también necesita un compilador MinGW en el `PATH`; la cadena MSVC necesita el enlazador de Visual Studio. Instalar el destino en una cadena distinta no lo hará disponible para el compilador activo.

Con `JAVA_HOME`, `ANDROID_HOME` y `NDK_HOME` configurados, ejecutar desde `desktop`:

```powershell
./tools/build-android.ps1 -Origin 'https://ORIGEN-HTTPS-OFICIAL' -DebugBuild
```

El origen se proporciona en el momento de compilar. El script lo valida y limita la política de red a ese origen. No se deben agregar credenciales al origen ni al repositorio. Una compilación de depuración es únicamente para pruebas: no es el instalador oficial.

## Estado de validación

Se compiló y empaquetó localmente un APK ARM64 de depuración con la dirección HTTPS del cliente Windows. La firma de depuración se verificó; no es una firma de distribución. Un APK x86_64 de depuración se instaló en el emulador Android y la pantalla de ingreso mostró el servidor central 1.8.0-rc5 como conectado por HTTPS. La autenticación, la instalación física, la cámara y los recorridos nativos todavía requieren validación. Las pruebas de navegador con datos simulados no sustituyen estas comprobaciones.

La exportación Android usa el selector del sistema y verifica por SHA-256 los bytes que se vuelven a leer. En un emulador x86_64 se ejecutó la función `exportFile` del cliente con un PDF de prueba de 110.831 bytes y el selector real de Android: el archivo guardado en Descargas coincidió con el original por SHA-256 (`fdfeddbcac8d80e837caab35551e4a88c424dc156b3cc1a92ec94fec1238312a`). La función se ejecutó aislada dentro del WebView de depuración: esto no valida el recorrido completo desde la interfaz, proveedores alternativos ni una tablet física. Abrir directamente el archivo desde SEFEL también está pendiente; no se debe presentar este recorrido como terminado.

La vista previa de presupuestos emitidos usa un visor integrado. El recorrido de dos páginas se verificó en navegador con un PDF sintético y respuestas simuladas. Además, el motor de PDF integrado renderizó la primera página del PDF de prueba aprobado dentro del WebView de un emulador x86_64, sin una sesión autenticada. Falta comprobar el recorrido completo con una sesión real y en una tablet física.

La distribución final también necesita una configuración de firma Android y custodia de la clave que permita actualizar la misma aplicación en el futuro. No se debe distribuir un APK sin validar su firma, conexión y compatibilidad con el backend oficial.

## Comprobación en Samsung

En una Galaxy Tab S10 Lite (SM-X400, Android 16), el APK ARM64 de depuración se instaló y la pantalla de acceso mostró el servidor central 1.8.0-rc5 conectado. El primer paquete mostró una advertencia sobre alineación de 16 KB. Se ajustó la compilación y se verificaron los segmentos ELF con alineación `0x4000` y el APK con `zipalign -c -P 16`; el paquete actualizado abrió la pantalla de acceso sin repetir la advertencia. El dispositivo probado usa páginas de 4 KB, por lo que esto no sustituye una prueba en un dispositivo con páginas de 16 KB. La sesión autenticada y los recorridos de obra siguen pendientes.
