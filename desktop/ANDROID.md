# Cliente Android de SEFEL

El proyecto Android utiliza el mismo cliente y la misma API HTTPS que Windows. No incluye una base de datos ni un servidor adicionales.

## Compilación de desarrollo

Se necesitan JDK, Android SDK y NDK, el destino Rust `aarch64-linux-android` y las herramientas nativas del equipo. En Windows, Tauri requiere que el sistema permita crear los enlaces simbólicos utilizados durante el empaquetado.

Con `JAVA_HOME`, `ANDROID_HOME` y `NDK_HOME` configurados, ejecutar desde `desktop`:

```powershell
./tools/build-android.ps1 -Origin 'https://ORIGEN-HTTPS-OFICIAL' -DebugBuild
```

El origen se proporciona en el momento de compilar. El script lo valida y limita la política de red a ese origen. No se deben agregar credenciales al origen ni al repositorio. Una compilación de depuración es únicamente para pruebas: no es el instalador oficial.

## Estado de validación

La biblioteca Rust para Android ARM64 se compiló localmente. El empaquetado no terminó porque el equipo rechazó la creación de un enlace simbólico. La conexión con el backend, la instalación, la cámara y los recorridos nativos todavía requieren validación. Las pruebas de navegador con datos simulados no sustituyen estas comprobaciones.

La exportación Android está preparada para usar el selector del sistema y verificar por SHA-256 los bytes que se vuelven a leer. La lógica tiene pruebas con componentes simulados, pero todavía no se ha validado en una tablet ni con un proveedor de documentos Android real. Abrir directamente el archivo desde SEFEL también está pendiente; no se debe presentar este recorrido como terminado.

La distribución final también necesita una configuración de firma Android y custodia de la clave que permita actualizar la misma aplicación en el futuro. No se debe distribuir un APK sin validar su firma, conexión y compatibilidad con el backend oficial.
