mod commands {
    use std::path::{Path, PathBuf};
    use std::process::Command;
    use std::sync::Mutex;
    use std::collections::HashSet;
    use std::time::{SystemTime, UNIX_EPOCH};
    use std::sync::atomic::{AtomicU64, Ordering};
    use sha2::{Sha256, Digest};
    use base64::Engine;

    #[cfg(target_os = "windows")]
    use std::os::windows::ffi::OsStringExt;

    static TEMP_COUNTER: AtomicU64 = AtomicU64::new(1);

    // In-memory registry of authorized exports created in this application session
    static AUTHORIZED_EXPORTS: Mutex<Option<HashSet<String>>> = Mutex::new(None);

    fn register_authorized_export(canonical_path: &str) {
        if let Ok(mut lock) = AUTHORIZED_EXPORTS.lock() {
            let set = lock.get_or_insert_with(HashSet::new);
            set.insert(canonical_path.to_string());
        }
    }

    fn is_authorized_export(canonical_path: &str) -> bool {
        if let Ok(lock) = AUTHORIZED_EXPORTS.lock() {
            if let Some(ref set) = *lock {
                return set.contains(canonical_path);
            }
        }
        false
    }

    #[derive(serde::Serialize, serde::Deserialize, Debug, Clone)]
    pub struct NativeExportResult {
        pub path: String,
        pub filename: String,
        pub sha256: String,
        pub bytes_written: usize,
        pub cancelled: bool,
    }

    #[cfg(target_os = "windows")]
    #[repr(C)]
    #[allow(non_snake_case)]
    struct OPENFILENAMEW {
        lStructSize: u32,
        hwndOwner: usize,
        hInstance: usize,
        lpstrFilter: *const u16,
        lpstrCustomFilter: *mut u16,
        nMaxCustFilter: u32,
        nFilterIndex: u32,
        lpstrFile: *mut u16,
        nMaxFile: u32,
        lpstrFileTitle: *mut u16,
        nMaxFileTitle: u32,
        lpstrInitialDir: *const u16,
        lpstrTitle: *const u16,
        Flags: u32,
        nFileOffset: u16,
        nFileExtension: u16,
        lpstrDefExt: *const u16,
        lCustData: usize,
        lpfnHook: usize,
        lpTemplateName: *const u16,
        pvReserved: usize,
        dwReserved: u32,
        FlagsEx: u32,
    }

    #[cfg(target_os = "windows")]
    #[link(name = "comdlg32")]
    extern "system" {
        fn GetSaveFileNameW(lpofn: *mut OPENFILENAMEW) -> i32;
        fn CommDlgExtendedError() -> u32;
    }

    #[cfg(target_os = "windows")]
    #[link(name = "kernel32")]
    extern "system" {
        fn MoveFileExW(lpExistingFileName: *const u16, lpNewFileName: *const u16, dwFlags: u32) -> i32;
    }

    const MAX_EXPORT_BASE64_BYTES: usize = 67_108_864; // ~50 MB decoded limit
    const ALLOWED_EXTENSIONS: &[&str] = &["pdf", "csv", "xlsx", "png", "jpg", "jpeg", "sqlite3", "txt", "json"];
    const RESERVED_DEVICE_NAMES: &[&str] = &[
        "CON", "PRN", "AUX", "NUL",
        "COM1", "COM2", "COM3", "COM4", "COM5", "COM6", "COM7", "COM8", "COM9",
        "LPT1", "LPT2", "LPT3", "LPT4", "LPT5", "LPT6", "LPT7", "LPT8", "LPT9",
    ];

    pub fn validate_save_path(path: &Path, expected_ext: &str) -> Result<(), String> {
        if !path.is_absolute() {
            return Err("La ruta de destino debe ser absoluta".into());
        }

        let path_str = path.to_string_lossy();

        // Reject UNC paths and network shares
        if path_str.starts_with(r"\\") || path_str.starts_with("//") {
            return Err("Ruta no permitida: no se permiten rutas de red o UNC (\\\\)".into());
        }

        // Check for Alternate Data Streams (ADS) e.g. "C:\dir\file.pdf:stream"
        // Valid Windows drive letter is "C:" at index 1. Any other colon is an ADS attack.
        if path_str.len() > 2 && path_str[2..].contains(':') {
            return Err("Ruta inválida: no se permiten flujos de datos alternativos (ADS)".into());
        }

        // Validate filename and stem
        let filename = path
            .file_name()
            .and_then(|f| f.to_str())
            .ok_or_else(|| "Nombre de archivo inválido o ausente".to_string())?;

        if filename.trim().is_empty() {
            return Err("El nombre de archivo no puede estar vacío".into());
        }

        // Check invalid characters
        if filename.chars().any(|c| matches!(c, '<' | '>' | '"' | '|' | '?' | '*')) {
            return Err("El nombre de archivo contiene caracteres prohibidos (< > \" | ? *)".into());
        }

        // Check reserved device names in Windows (e.g. CON, NUL, COM1, even with extension like CON.pdf)
        let file_stem = path
            .file_stem()
            .and_then(|s| s.to_str())
            .unwrap_or("")
            .to_uppercase();
        if RESERVED_DEVICE_NAMES.contains(&file_stem.as_str()) {
            return Err(format!("'{}' es un nombre reservado del sistema operativo", file_stem));
        }

        // Validate extension
        let ext = path
            .extension()
            .and_then(|e| e.to_str())
            .unwrap_or("")
            .to_lowercase();
        if ext.is_empty() {
            return Err("El archivo debe tener una extensión válida".into());
        }

        if !ALLOWED_EXTENSIONS.contains(&ext.as_str()) {
            return Err(format!("Extensión '.{}' no permitida por seguridad", ext));
        }

        let exp_clean = expected_ext.trim_start_matches('.').to_lowercase();
        if !exp_clean.is_empty() && ext != exp_clean {
            return Err(format!("La extensión '.{}' no coincide con el formato esperado '.{}'", ext, exp_clean));
        }

        // Verify parent directory exists and is a directory (no arbitrary creation)
        let parent = path.parent().ok_or_else(|| "Directorio superior inexistente".to_string())?;
        if !parent.exists() {
            return Err("El directorio seleccionado no existe en el sistema".into());
        }
        if !parent.is_dir() {
            return Err("La ruta seleccionada no pertenece a un directorio válido".into());
        }

        // Symlink and Reparse Point / Junction validation across path and all ancestors
        #[cfg(target_os = "windows")]
        {
            use std::os::windows::fs::MetadataExt;
            const FILE_ATTRIBUTE_REPARSE_POINT: u32 = 0x00000400;

            let mut current: Option<&Path> = Some(path);
            while let Some(p) = current {
                if let Ok(meta) = std::fs::symlink_metadata(p) {
                    if meta.file_type().is_symlink() || (meta.file_attributes() & FILE_ATTRIBUTE_REPARSE_POINT) != 0 {
                        return Err("Ruta no permitida: se detectó un enlace simbólico o punto de reanálisis (reparse point / junction)".into());
                    }
                }
                current = p.parent();
            }
        }

        #[cfg(not(target_os = "windows"))]
        {
            let mut current: Option<&Path> = Some(path);
            while let Some(p) = current {
                if let Ok(meta) = std::fs::symlink_metadata(p) {
                    if meta.file_type().is_symlink() {
                        return Err("Ruta no permitida: se detectó un enlace simbólico".into());
                    }
                }
                current = p.parent();
            }
        }

        Ok(())
    }

    #[cfg(target_os = "windows")]
    fn open_win32_save_dialog(
        default_name: &str,
        filter_ext: &str,
        filter_desc: &str,
    ) -> Result<Option<PathBuf>, String> {
        use std::os::windows::ffi::OsStrExt;
        use std::ffi::OsStr;

        let clean_ext = filter_ext.trim_start_matches('.');
        let filter_str = format!("{} (*.{})\0*.{}\0Todos los archivos (*.*)\0*.*\0\0", filter_desc, clean_ext, clean_ext);
        let filter_wide: Vec<u16> = OsStr::new(&filter_str).encode_wide().collect();

        let title_str = "Guardar como - SEFEL 2.0\0";
        let title_wide: Vec<u16> = OsStr::new(title_str).encode_wide().collect();

        let def_ext_wide: Vec<u16> = OsStr::new(&format!("{}\0", clean_ext)).encode_wide().collect();

        let mut file_buf = vec![0u16; 1024];
        let def_name_wide: Vec<u16> = OsStr::new(default_name).encode_wide().collect();
        for (i, &c) in def_name_wide.iter().enumerate().take(1023) {
            file_buf[i] = c;
        }

        let mut ofn: OPENFILENAMEW = unsafe { std::mem::zeroed() };
        ofn.lStructSize = std::mem::size_of::<OPENFILENAMEW>() as u32;
        ofn.lpstrFilter = filter_wide.as_ptr();
        ofn.nFilterIndex = 1;
        ofn.lpstrFile = file_buf.as_mut_ptr();
        ofn.nMaxFile = file_buf.len() as u32;
        ofn.lpstrTitle = title_wide.as_ptr();
        ofn.lpstrDefExt = def_ext_wide.as_ptr();
        // OFN_OVERWRITEPROMPT (0x02) | OFN_PATHMUSTEXIST (0x800) | OFN_NOCHANGEDIR (0x08) | OFN_EXPLORER (0x80000)
        ofn.Flags = 0x00000002 | 0x00000800 | 0x00000008 | 0x00080000;

        let success = unsafe { GetSaveFileNameW(&mut ofn) };
        if success != 0 {
            let end = file_buf.iter().position(|&c| c == 0).unwrap_or(file_buf.len());
            let path_os = std::ffi::OsString::from_wide(&file_buf[..end]);
            Ok(Some(PathBuf::from(path_os)))
        } else {
            let err_code = unsafe { CommDlgExtendedError() };
            if err_code != 0 {
                Err(format!("Error en el diálogo del sistema (código 0x{:04X})", err_code))
            } else {
                // Cancelled by user
                Ok(None)
            }
        }
    }

    #[cfg(not(target_os = "windows"))]
    fn open_win32_save_dialog(
        default_name: &str,
        _filter_ext: &str,
        _filter_desc: &str,
    ) -> Result<Option<PathBuf>, String> {
        Ok(Some(PathBuf::from(default_name)))
    }

    #[derive(Debug, Clone, PartialEq, Eq)]
    pub enum DestinationAuthorization {
        MustNotExist,
        AuthorizedOverwrite {
            initial_size: u64,
            initial_modified: SystemTime,
        },
    }

    fn write_file_atomically_and_verify(
        target_path: &Path,
        bytes: &[u8],
        auth: DestinationAuthorization,
    ) -> Result<(usize, String), String> {
        use std::io::Write;
        let parent = target_path.parent().ok_or_else(|| "Directorio destino inválido".to_string())?;

        // Compute pre-write expected SHA-256
        let mut hasher = Sha256::new();
        hasher.update(bytes);
        let expected_sha256 = format!("{:x}", hasher.finalize());

        // Exclusive temporary file creation loop (create_new = true to prevent TOCTOU / pre-creation hijack)
        let mut temp_path = PathBuf::new();
        let mut temp_file_opt = None;

        for _attempt in 0..10 {
            let timestamp = SystemTime::now()
                .duration_since(UNIX_EPOCH)
                .map(|d| d.as_nanos())
                .unwrap_or(0);
            let counter = TEMP_COUNTER.fetch_add(1, Ordering::Relaxed);
            let rand_nonce: u32 = (timestamp as u32) ^ ((counter as u32) << 16) ^ (std::process::id() as u32);
            let temp_filename = format!(".sefel_tmp_{}_{}_{}_{:08x}.tmp", timestamp, std::process::id(), counter, rand_nonce);
            let candidate = parent.join(temp_filename);

            match std::fs::OpenOptions::new()
                .write(true)
                .create_new(true)
                .open(&candidate)
            {
                Ok(file) => {
                    temp_path = candidate;
                    temp_file_opt = Some(file);
                    break;
                }
                Err(e) if e.kind() == std::io::ErrorKind::AlreadyExists => {
                    continue;
                }
                Err(e) => {
                    return Err(format!("No se pudo crear archivo temporal seguro: {e}"));
                }
            }
        }

        let mut temp_file = temp_file_opt.ok_or_else(|| "Excedido el límite de reintentos para archivo temporal único".to_string())?;

        // Write content and flush to physical storage
        if let Err(e) = temp_file.write_all(bytes) {
            drop(temp_file);
            let _ = std::fs::remove_file(&temp_path);
            return Err(format!("No se pudo escribir archivo temporal: {e}"));
        }
        if let Err(e) = temp_file.sync_all() {
            drop(temp_file);
            let _ = std::fs::remove_file(&temp_path);
            return Err(format!("No se pudo sincronizar archivo temporal a disco: {e}"));
        }
        drop(temp_file); // Close file handle before reading / moving

        // Read and verify on-disk size and SHA-256
        let disk_bytes = std::fs::read(&temp_path).map_err(|e| {
            let _ = std::fs::remove_file(&temp_path);
            format!("Error al verificar archivo temporal en disco: {e}")
        })?;

        if disk_bytes.len() != bytes.len() {
            let _ = std::fs::remove_file(&temp_path);
            return Err(format!("Discrepancia de tamaño en disco (esperado: {}, escrito: {})", bytes.len(), disk_bytes.len()));
        }

        let mut verify_hasher = Sha256::new();
        verify_hasher.update(&disk_bytes);
        let on_disk_sha256 = format!("{:x}", verify_hasher.finalize());

        if on_disk_sha256 != expected_sha256 {
            let _ = std::fs::remove_file(&temp_path);
            return Err("Fallo de integridad criptográfica: el hash en disco no coincide con los datos originales".into());
        }

        // Validate destination state against authorization token right before atomic move
        match auth {
            DestinationAuthorization::MustNotExist => {
                if target_path.exists() {
                    let _ = std::fs::remove_file(&temp_path);
                    return Err(format!(
                        "Conflicto de seguridad en destino: el archivo '{}' fue creado concurrentemente tras la autorización. Operación cancelada.",
                        target_path.display()
                    ));
                }
            }
            DestinationAuthorization::AuthorizedOverwrite { initial_size, initial_modified } => {
                if !target_path.exists() {
                    let _ = std::fs::remove_file(&temp_path);
                    return Err(format!(
                        "El archivo original '{}' fue eliminado concurrentemente antes de completar el guardado.",
                        target_path.display()
                    ));
                }
                if let Ok(current_meta) = std::fs::metadata(target_path) {
                    let current_len = current_meta.len();
                    let current_mod = current_meta.modified().unwrap_or(UNIX_EPOCH);
                    if current_len != initial_size || current_mod != initial_modified {
                        let _ = std::fs::remove_file(&temp_path);
                        return Err(format!(
                            "Alerta de seguridad: el archivo destino '{}' fue modificado por otro proceso tras autorizar la sobrescritura. Operación cancelada para prevenir pérdida de datos.",
                            target_path.display()
                        ));
                    }
                }
            }
        }

        // Atomically replace target file
        #[cfg(target_os = "windows")]
        {
            use std::os::windows::ffi::OsStrExt;
            use std::ffi::OsStr;

            let temp_wide: Vec<u16> = OsStr::new(temp_path.as_os_str()).encode_wide().chain(std::iter::once(0)).collect();
            let target_wide: Vec<u16> = OsStr::new(target_path.as_os_str()).encode_wide().chain(std::iter::once(0)).collect();

            let flags = match auth {
                DestinationAuthorization::AuthorizedOverwrite { .. } => 0x00000001 | 0x00000008, // MOVEFILE_REPLACE_EXISTING | MOVEFILE_WRITE_THROUGH
                DestinationAuthorization::MustNotExist => 0x00000008, // MOVEFILE_WRITE_THROUGH only
            };

            let ret = unsafe {
                MoveFileExW(temp_wide.as_ptr(), target_wide.as_ptr(), flags)
            };
            if ret == 0 {
                let err = std::io::Error::last_os_error();
                let _ = std::fs::remove_file(&temp_path);
                if target_path.exists() && matches!(auth, DestinationAuthorization::MustNotExist) {
                    return Err(format!(
                        "Conflicto de concurrencia en destino: el archivo '{}' fue creado por otro proceso tras autorizar el guardado. Sobrescritura bloqueada por seguridad.",
                        target_path.display()
                    ));
                }
                return Err(format!("Error del sistema al mover archivo a destino {}: {err}", target_path.display()));
            }
        }

        #[cfg(not(target_os = "windows"))]
        {
            if matches!(auth, DestinationAuthorization::MustNotExist) && target_path.exists() {
                let _ = std::fs::remove_file(&temp_path);
                return Err(format!(
                    "Conflicto de concurrencia en destino: el archivo '{}' fue creado por otro proceso tras autorizar el guardado.",
                    target_path.display()
                ));
            }
            std::fs::rename(&temp_path, target_path).map_err(|e| {
                let _ = std::fs::remove_file(&temp_path);
                format!("Error al renombrar archivo temporal a destino: {e}")
            })?;
        }

        // Post-write confirmation and final SHA-256 integrity verification
        let final_bytes = std::fs::read(target_path).map_err(|e| format!("Error al verificar archivo final en destino: {e}"))?;
        if final_bytes.len() != bytes.len() {
            return Err("El archivo final guardado presenta un tamaño inconsistente".into());
        }

        let mut final_hasher = Sha256::new();
        final_hasher.update(&final_bytes);
        let final_sha256 = format!("{:x}", final_hasher.finalize());
        if final_sha256 != expected_sha256 {
            return Err("Fallo de integridad criptográfica post-reemplazo atómico en archivo final".into());
        }

        // Register authorized export for subsequent secure opening
        if let Ok(canonical) = std::fs::canonicalize(target_path) {
            register_authorized_export(&canonical.to_string_lossy());
        }

        Ok((bytes.len(), expected_sha256))
    }

    /// Single unified secure native export operation:
    /// 1. Receives suggested filename and authorized content in Base64
    /// 2. Opens native Win32 "Guardar como" dialog with overwrite prompt
    /// 3. Validates target path against security rules (no ADS, no reserved names, allowed extensions)
    /// 4. Decodes and writes atomically with pre- and post-write SHA-256 verification
    /// 5. Registers canonical path in session authorization registry
    /// 6. Returns verified metadata or clean cancellation
    #[tauri::command]
    pub fn export_file_dialog_native(
        default_name: String,
        filter_ext: String,
        filter_desc: String,
        data_base64: String,
    ) -> Result<NativeExportResult, String> {
        if data_base64.len() > MAX_EXPORT_BASE64_BYTES {
            return Err("El contenido a exportar excede el límite máximo de seguridad (50 MB)".into());
        }

        let clean_ext = filter_ext.trim_start_matches('.').to_lowercase();
        if !ALLOWED_EXTENSIONS.contains(&clean_ext.as_str()) {
            return Err(format!("Extensión '.{}' no permitida por seguridad", clean_ext));
        }

        // Open native Win32 Save As dialog
        let chosen_path = open_win32_save_dialog(&default_name, &clean_ext, &filter_desc)?;
        let target_path = match chosen_path {
            Some(p) => p,
            None => {
                return Ok(NativeExportResult {
                    path: String::new(),
                    filename: default_name,
                    sha256: String::new(),
                    bytes_written: 0,
                    cancelled: true,
                });
            }
        };

        // Strictly validate destination path
        validate_save_path(&target_path, &clean_ext)?;

        // Capture cryptographic/metadata authorization token linked to the confirmed file
        let auth = if target_path.exists() {
            let meta = std::fs::metadata(&target_path)
                .map_err(|e| format!("Error al inspeccionar destino existente: {e}"))?;
            if !meta.is_file() {
                return Err("El destino existente no es un archivo regular válido".into());
            }
            DestinationAuthorization::AuthorizedOverwrite {
                initial_size: meta.len(),
                initial_modified: meta.modified().unwrap_or(UNIX_EPOCH),
            }
        } else {
            DestinationAuthorization::MustNotExist
        };

        // Decode Base64 content
        let bytes = base64::engine::general_purpose::STANDARD
            .decode(&data_base64)
            .map_err(|e| format!("Error al decodificar contenido Base64: {e}"))?;

        // Atomic write, verify on disk and register
        let (bytes_written, sha256_hex) = write_file_atomically_and_verify(&target_path, &bytes, auth)?;

        let filename = target_path
            .file_name()
            .map(|f| f.to_string_lossy().to_string())
            .unwrap_or(default_name);

        Ok(NativeExportResult {
            path: target_path.to_string_lossy().to_string(),
            filename,
            sha256: sha256_hex,
            bytes_written,
            cancelled: false,
        })
    }

    #[tauri::command]
    pub fn open_file_native(path: String) -> Result<(), String> {
        let canonical = std::fs::canonicalize(&path).map_err(|e| format!("Ruta inválida o archivo inexistente: {e}"))?;
        if !canonical.is_file() {
            return Err("El destino no es un archivo regular válido".into());
        }

        let canonical_str = canonical.to_string_lossy().to_string();

        // Security check: Must be an authorized export from this session
        if !is_authorized_export(&canonical_str) {
            return Err("Acceso denegado: este archivo no fue exportado ni autorizado en la sesión actual de SEFEL".into());
        }

        let ext = canonical
            .extension()
            .and_then(|e| e.to_str())
            .unwrap_or("")
            .to_lowercase();
        if !ALLOWED_EXTENSIONS.contains(&ext.as_str()) {
            return Err(format!("Extensión '.{}' no permitida para apertura directa", ext));
        }

        #[cfg(target_os = "windows")]
        {
            Command::new("explorer")
                .arg(&canonical)
                .spawn()
                .map_err(|e| format!("Error al abrir archivo con visor del sistema: {e}"))?;
        }
        #[cfg(not(target_os = "windows"))]
        {
            Command::new("xdg-open")
                .arg(&canonical)
                .spawn()
                .map_err(|e| format!("Error al abrir archivo: {e}"))?;
        }
        Ok(())
    }

    #[tauri::command]
    pub fn show_in_folder_native(path: String) -> Result<(), String> {
        let canonical = std::fs::canonicalize(&path).map_err(|e| format!("Ruta inválida: {e}"))?;

        let canonical_str = canonical.to_string_lossy().to_string();
        if !is_authorized_export(&canonical_str) {
            return Err("Acceso denegado: ubicación no autorizada para exploración en la sesión actual".into());
        }

        #[cfg(target_os = "windows")]
        {
            Command::new("explorer")
                .arg(format!("/select,{}", canonical.display()))
                .spawn()
                .map_err(|e| format!("Error al abrir el explorador de Windows: {e}"))?;
        }
        #[cfg(not(target_os = "windows"))]
        {
            let parent = canonical.parent().unwrap_or(&canonical);
            Command::new("xdg-open")
                .arg(parent)
                .spawn()
                .map_err(|e| format!("Error al abrir carpeta: {e}"))?;
        }
        Ok(())
    }

    #[cfg(test)]
    mod tests {
        use super::*;

        #[test]
        fn test_validate_path_rejects_relative() {
            let res = validate_save_path(Path::new("report.pdf"), "pdf");
            assert!(res.is_err());
            assert!(res.unwrap_err().contains("absoluta"));
        }

        #[test]
        fn test_validate_path_rejects_disallowed_extension() {
            #[cfg(target_os = "windows")]
            let path = Path::new("C:\\Windows\\temp\\malicious.exe");
            #[cfg(not(target_os = "windows"))]
            let path = Path::new("/tmp/malicious.exe");

            let res = validate_save_path(path, "exe");
            assert!(res.is_err());
            assert!(res.unwrap_err().contains("no permitida"));
        }

        #[test]
        fn test_validate_path_accepts_xlsx() {
            #[cfg(target_os = "windows")]
            let path = Path::new("C:\\sefel_test_plantilla.xlsx");
            #[cfg(not(target_os = "windows"))]
            let path = Path::new("/tmp/sefel_test_plantilla.xlsx");
            assert!(validate_save_path(path, "xlsx").is_ok());
        }

        #[test]
        fn test_validate_path_rejects_extension_mismatch() {
            #[cfg(target_os = "windows")]
            let path = Path::new("C:\\Windows\\temp\\report.csv");
            #[cfg(not(target_os = "windows"))]
            let path = Path::new("/tmp/report.csv");

            let res = validate_save_path(path, "pdf");
            assert!(res.is_err());
            assert!(res.unwrap_err().contains("no coincide"));
        }

        #[test]
        fn test_validate_path_rejects_reserved_windows_names() {
            #[cfg(target_os = "windows")]
            {
                let con_path = Path::new("C:\\Windows\\temp\\CON.pdf");
                assert!(validate_save_path(con_path, "pdf").unwrap_err().contains("reservado"));

                let nul_path = Path::new("C:\\Windows\\temp\\nul.csv");
                assert!(validate_save_path(nul_path, "csv").unwrap_err().contains("reservado"));

                let com1_path = Path::new("C:\\Windows\\temp\\COM1.txt");
                assert!(validate_save_path(com1_path, "txt").unwrap_err().contains("reservado"));
            }
        }

        #[test]
        fn test_validate_path_rejects_alternate_data_streams() {
            #[cfg(target_os = "windows")]
            {
                let ads_path = Path::new("C:\\Windows\\temp\\file.pdf:hidden");
                assert!(validate_save_path(ads_path, "pdf").unwrap_err().contains("ADS"));
            }
        }

        #[test]
        fn test_authorization_tracking() {
            let path_test = "C:\\sefel_test_export_doc.pdf";
            assert!(!is_authorized_export(path_test));
            register_authorized_export(path_test);
            assert!(is_authorized_export(path_test));
        }

        #[test]
        fn test_validate_path_rejects_unc() {
            let unc1 = Path::new(r"\\servidor\compartido\reporte.pdf");
            assert!(validate_save_path(unc1, "pdf").unwrap_err().contains("UNC"));

            let unc2 = Path::new("//192.168.1.100/data/reporte.pdf");
            assert!(validate_save_path(unc2, "pdf").unwrap_err().contains("UNC"));
        }

        fn isolated_temp_dir() -> PathBuf {
            let timestamp = SystemTime::now().duration_since(UNIX_EPOCH).unwrap().as_nanos();
            let counter = TEMP_COUNTER.fetch_add(1, Ordering::Relaxed);
            let dir = std::env::temp_dir().join(format!(
                "sefel_test_dir_{}_{}_{}", std::process::id(), timestamp, counter
            ));
            std::fs::create_dir(&dir).unwrap();
            dir
        }

        #[test]
        fn test_atomic_write_new_destination_succeeds() {
            let temp_dir = isolated_temp_dir();
            let target_file = temp_dir.join("sefel_test_new.pdf");
            let test_data = b"SEFEL 2.0 Test PDF Payload New File";

            let res = write_file_atomically_and_verify(&target_file, test_data, DestinationAuthorization::MustNotExist);
            assert!(res.is_ok(), "{res:?}");
            let (written, hash) = res.unwrap();
            assert_eq!(written, test_data.len());
            assert!(!hash.is_empty());
            assert!(target_file.exists());

            let _ = std::fs::remove_dir_all(&temp_dir);
        }

        #[test]
        fn test_atomic_write_existing_destination_with_auth_succeeds() {
            let temp_dir = isolated_temp_dir();
            let target_file = temp_dir.join("sefel_test_existing.pdf");
            std::fs::write(&target_file, b"Original Content Pre-existing").unwrap();
            let meta = std::fs::metadata(&target_file).unwrap();
            let auth = DestinationAuthorization::AuthorizedOverwrite {
                initial_size: meta.len(),
                initial_modified: meta.modified().unwrap(),
            };

            let new_data = b"Overwritten Content With Authorization";
            let res = write_file_atomically_and_verify(&target_file, new_data, auth);
            assert!(res.is_ok(), "{res:?}");
            assert_eq!(std::fs::read(&target_file).unwrap(), new_data);

            let _ = std::fs::remove_dir_all(&temp_dir);
        }

        #[test]
        fn test_atomic_write_rejects_unauthorized_overwrite_when_file_exists() {
            let temp_dir = isolated_temp_dir();
            let target_file = temp_dir.join("sefel_test_conflict.pdf");
            std::fs::write(&target_file, b"Original Content That Appeared Concurrently").unwrap();

            let attempt_data = b"Malicious or Concurrent Payload Without Overwrite Authorization";
            let res = write_file_atomically_and_verify(&target_file, attempt_data, DestinationAuthorization::MustNotExist);
            assert!(res.is_err());
            let err = res.unwrap_err();
            assert!(err.contains("Conflicto de seguridad en destino") || err.contains("Conflicto de concurrencia"));

            // Verify original file was NOT overwritten
            assert_eq!(std::fs::read(&target_file).unwrap(), b"Original Content That Appeared Concurrently");

            let _ = std::fs::remove_dir_all(&temp_dir);
        }

        #[test]
        fn test_atomic_write_rejects_overwrite_when_file_modified_after_auth() {
            let temp_dir = isolated_temp_dir();
            let target_file = temp_dir.join("sefel_test_modified.pdf");
            std::fs::write(&target_file, b"Original Content").unwrap();

            // Simulate authorization at size 16
            let auth = DestinationAuthorization::AuthorizedOverwrite {
                initial_size: 16,
                initial_modified: UNIX_EPOCH, // Stale timestamp to simulate concurrent tampering
            };

            let attempt_data = b"New Content";
            let res = write_file_atomically_and_verify(&target_file, attempt_data, auth);
            assert!(res.is_err());
            let err = res.unwrap_err();
            assert!(err.contains("Alerta de seguridad") || err.contains("modificado por otro proceso"));

            let _ = std::fs::remove_dir_all(&temp_dir);
        }
    }
}

#[tauri::command]
fn keyboard_locks() -> Option<(bool, bool)> {
    #[cfg(target_os = "windows")]
    {
        #[link(name = "user32")]
        extern "system" {
            fn GetKeyState(key: i32) -> i16;
        }
        // Read the toggle bit only. No global hook or keystroke is retained.
        Some(unsafe { (GetKeyState(0x14) & 1 != 0, GetKeyState(0x90) & 1 != 0) })
    }
    #[cfg(not(target_os = "windows"))]
    {
        None
    }
}

#[cfg(feature = "staging-updater")]
fn run_staging_update_trial(app: &tauri::AppHandle) {
    use tauri_plugin_updater::UpdaterExt;

    let mut args = std::env::args_os().skip(1);
    let Some(action) = args.next() else {
        return;
    };
    let install = match action.to_str() {
        Some("--staging-verify-update") => false,
        Some("--staging-install-update") => true,
        _ => return,
    };
    if args.next().is_some() {
        app.exit(2);
        return;
    }

    // The optional fixture CA is compiled into the staging client, never installed in Windows.
    let root = match option_env!("SEFEL_STAGING_UPDATER_CA_PEM")
        .map(|pem| reqwest::Certificate::from_pem(pem.as_bytes()))
        .transpose()
    {
        Ok(root) => root,
        Err(_) => {
            app.exit(2);
            return;
        }
    };

    let app = app.clone();
    tauri::async_runtime::spawn(async move {
        let result = async {
            let updater = app
                .updater_builder()
                .timeout(std::time::Duration::from_secs(30))
                .configure_client(move |client| {
                    let client = client
                        .https_only(true)
                        .redirect(reqwest::redirect::Policy::none());
                    match &root {
                        Some(root) => client.tls_certs_only([root.clone()]).no_proxy(),
                        None => client,
                    }
                })
                .build()?;
            let Some(update) = updater.check().await? else {
                return Ok::<i32, tauri_plugin_updater::Error>(3);
            };
            if install {
                update.download_and_install(|_, _| {}, || {}).await?;
            } else {
                update.download(|_, _| {}, || {}).await?;
            }
            Ok(0)
        }
        .await;
        app.exit(result.unwrap_or(1));
    });
}

#[cfg_attr(mobile, tauri::mobile_entry_point)]
pub fn run() {
    tauri::Builder::default()
        .plugin(tauri_plugin_http::init())
        .invoke_handler(tauri::generate_handler![
            commands::export_file_dialog_native,
            commands::open_file_native,
            commands::show_in_folder_native,
            keyboard_locks
        ])
        .setup(|app| {
            #[cfg(target_os = "android")]
            {
                app.handle().plugin(tauri_plugin_fs::init())?;
                app.handle().plugin(tauri_plugin_dialog::init())?;
            }
            #[cfg(feature = "staging-updater")]
            if matches!(
                app.config().identifier.as_str(),
                "cl.sefel.desktop.staging" | "cl.sefel.desktop.staging.a007"
            ) {
                app.handle()
                    .plugin(tauri_plugin_updater::Builder::new().build())?;
                run_staging_update_trial(app.handle());
            }
            if cfg!(debug_assertions) {
                app.handle().plugin(
                    tauri_plugin_log::Builder::default()
                        .level(log::LevelFilter::Info)
                        .build(),
                )?;
            }
            Ok(())
        })
        .run(tauri::generate_context!())
        .expect("error while building tauri application");
}
