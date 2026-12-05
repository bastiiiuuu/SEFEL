fn main() {
    if std::env::var("CARGO_CFG_TARGET_OS").as_deref() == Ok("windows")
        && std::env::var("CARGO_CFG_TARGET_ENV").as_deref() == Ok("gnu")
    {
        let out = std::path::PathBuf::from(std::env::var_os("OUT_DIR").expect("OUT_DIR"));
        let manifest = out.join("common-controls.manifest");
        let resources = out.join("common-controls.rc");
        let object = out.join("common-controls.o");
        std::fs::write(
            &manifest,
            r#"<assembly xmlns="urn:schemas-microsoft-com:asm.v1" manifestVersion="1.0">
  <dependency>
    <dependentAssembly>
      <assemblyIdentity type="win32" name="Microsoft.Windows.Common-Controls"
        version="6.0.0.0" processorArchitecture="*" publicKeyToken="6595b64144ccf1df" language="*" />
    </dependentAssembly>
  </dependency>
</assembly>"#,
        )
        .expect("write Common Controls manifest");
        std::fs::write(
            &resources,
            format!(
                "1 24 \"{}\"\n",
                manifest.display().to_string().replace('\\', "/")
            ),
        )
        .expect("write Windows resources");
        let result = std::process::Command::new("windres")
            .arg(&resources)
            .args(["-O", "coff", "-o"])
            .arg(&object)
            .status()
            .expect("run windres from the Windows GNU toolchain");
        assert!(result.success(), "compile Common Controls manifest");

        // Cargo also links this resource into the library test runner.
        println!("cargo:rustc-link-arg={}", object.display());
        tauri_build::try_build(
            tauri_build::Attributes::new()
                .windows_attributes(tauri_build::WindowsAttributes::new_without_app_manifest()),
        )
        .expect("build Tauri Windows resources");
    } else {
        tauri_build::build();
    }
}
