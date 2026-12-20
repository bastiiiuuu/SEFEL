# Add project specific ProGuard rules here.
# Tauri's native bridge resolves these members and plugin classes by name.
# R8 cannot see those JNI/reflection calls and otherwise removes or renames
# getPluginManager(), causing release builds to crash immediately on launch.
-keep class cl.sefel.desktop.TauriActivity { *; }
-keep class cl.sefel.desktop.MainActivity { *; }
-keep class app.tauri.** { *; }
# You can control the set of applied configuration files using the
# proguardFiles setting in build.gradle.
#
# For more details, see
#   http://developer.android.com/guide/developing/tools/proguard.html

# If your project uses WebView with JS, uncomment the following
# and specify the fully qualified class name to the JavaScript interface
# class:
#-keepclassmembers class fqcn.of.javascript.interface.for.webview {
#   public *;
#}

# Uncomment this to preserve the line number information for
# debugging stack traces.
#-keepattributes SourceFile,LineNumberTable

# If you keep the line number information, uncomment this to
# hide the original source file name.
#-renamesourcefileattribute SourceFile
