fn main() {
  println!("cargo:rustc-link-lib=comdlg32");

  #[cfg(target_os = "windows")]
  {
    // Embed Windows Common Controls 6.0 manifest into binaries (including cargo test runners)
    // to ensure comctl32.dll v6 is loaded from WinSxS, resolving TaskDialogIndirect and themed controls.
    let out_dir = std::env::var("OUT_DIR").unwrap_or_else(|_| ".".into());
    let manifest_path = std::path::Path::new(&out_dir).join("comctl6.manifest");
    let rc_path = std::path::Path::new(&out_dir).join("comctl6.rc");
    let res_path = std::path::Path::new(&out_dir).join("comctl6.res");

    let manifest_xml = r#"<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<assembly xmlns="urn:schemas-microsoft-com:asm.v1" manifestVersion="1.0">
  <dependency>
    <dependentAssembly>
      <assemblyIdentity
        type="win32"
        name="Microsoft.Windows.Common-Controls"
        version="6.0.0.0"
        processorArchitecture="*"
        publicKeyToken="6595b64144ccf1df"
        language="*"
      />
    </dependentAssembly>
  </dependency>
</assembly>"#;

    if std::fs::write(&manifest_path, manifest_xml).is_ok() {
      let rc_content = format!("1 24 \"{}\"\n", manifest_path.to_str().unwrap().replace('\\', "/"));
      if std::fs::write(&rc_path, rc_content).is_ok() {
        let windres_cmd = if std::process::Command::new("windres").arg("--version").output().is_ok() {
          Some("windres".to_string())
        } else if std::path::Path::new(r"C:\Users\basti\Downloads\toolchain\w64devkit\bin\windres.exe").exists() {
          Some(r"C:\Users\basti\Downloads\toolchain\w64devkit\bin\windres.exe".to_string())
        } else {
          None
        };

        if let Some(cmd) = windres_cmd {
          let status = std::process::Command::new(cmd)
            .args(&[rc_path.to_str().unwrap(), "-O", "coff", "-o", res_path.to_str().unwrap()])
            .status();
          if let Ok(s) = status {
            if s.success() {
              println!("cargo:rustc-link-arg={}", res_path.to_str().unwrap());
            }
          }
        }
      }
    }
  }

  tauri_build::build()
}
