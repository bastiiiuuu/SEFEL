import { saveAs } from 'file-saver';

export interface NativeExportResult {
  path: string;
  filename: string;
  sha256: string;
  bytesWritten: number;
  isNative: boolean;
  cancelled?: boolean;
}

export function isTauriEnvironment(): boolean {
  return typeof window !== 'undefined' && '__TAURI_INTERNALS__' in window;
}

function toBase64(content: Uint8Array | string): string {
  if (typeof content === 'string') {
    return btoa(unescape(encodeURIComponent(content)));
  }
  let binary = '';
  const len = content.byteLength;
  for (let i = 0; i < len; i++) {
    binary += String.fromCharCode(content[i]);
  }
  return btoa(binary);
}

async function computeSha256(data: Uint8Array | string): Promise<string> {
  const bytes = typeof data === 'string' ? new TextEncoder().encode(data) : data;
  if (typeof crypto !== 'undefined' && crypto.subtle) {
    const hashBuffer = await crypto.subtle.digest('SHA-256', bytes);
    const hashArray = Array.from(new Uint8Array(hashBuffer));
    return hashArray.map((b) => b.toString(16).padStart(2, '0')).join('');
  }
  return 'SHA-256 no disponible';
}

export async function exportFile(
  filename: string,
  content: Uint8Array | string,
  mimeType: string
): Promise<NativeExportResult> {
  if (isTauriEnvironment()) {
    if (typeof navigator !== 'undefined' && /Android/i.test(navigator.userAgent)) {
      if (typeof crypto === 'undefined' || !crypto.subtle) throw new Error('No está disponible la verificación SHA-256 del documento.');
      const extension = filename.split('.').pop()?.toLowerCase() ?? '';
      if (!/^[^\\/:*?"<>|]+$/.test(filename) || [...filename].some((character) => character.charCodeAt(0) < 32) ||
          !['pdf', 'csv', 'xlsx', 'png', 'jpg', 'jpeg', 'sqlite3', 'txt', 'json'].includes(extension)) {
        throw new Error('El nombre o formato del archivo no está permitido.');
      }
      const bytes = typeof content === 'string' ? new TextEncoder().encode(content) : content;
      if (bytes.byteLength === 0 || bytes.byteLength > 50_000_000) throw new Error('El archivo está vacío o supera el tamaño permitido.');
      const expectedHash = await computeSha256(bytes);
      const { save } = await import('@tauri-apps/plugin-dialog');
      const uri = await save({ defaultPath: filename, filters: [{ name: 'Documento SEFEL', extensions: [extension] }] });
      if (!uri) return { path: '', filename, sha256: '', bytesWritten: 0, isNative: true, cancelled: true };
      if (!uri.startsWith('content://')) throw new Error('El selector no devolvió un destino autorizado de Android.');
      const { readFile, writeFile } = await import('@tauri-apps/plugin-fs');
      await writeFile(uri, bytes);
      const saved = await readFile(uri);
      if (saved.byteLength !== bytes.byteLength || await computeSha256(saved) !== expectedHash) {
        throw new Error('No se pudo verificar el archivo guardado. Revise el destino antes de volver a intentar.');
      }
      return { path: uri, filename, sha256: expectedHash, bytesWritten: saved.byteLength, isNative: true, cancelled: false };
    }

    const base64Data = toBase64(content);
    const { invoke } = await import('@tauri-apps/api/core');

    const ext = filename.split('.').pop()?.toLowerCase() || 'dat';
    let desc = 'Archivo';
    if (ext === 'pdf') desc = 'Documento PDF Oficial';
    else if (ext === 'csv') desc = 'Archivo de Datos CSV (RFC 4180)';
    else if (ext === 'xlsx') desc = 'Planilla Excel';
    else if (ext === 'sqlite3') desc = 'Copia de Seguridad SQLite';
    else if (ext === 'json') desc = 'Archivo de Configuración JSON';
    else if (ext === 'txt') desc = 'Documento de Texto';

    try {
      const res = await invoke<{
        path: string;
        filename: string;
        sha256: string;
        bytes_written: number;
        cancelled: boolean;
      }>('export_file_dialog_native', {
        defaultName: filename,
        filterExt: ext,
        filterDesc: desc,
        dataBase64: base64Data,
      });

      if (res.cancelled) {
        return {
          path: '',
          filename,
          sha256: '',
          bytesWritten: 0,
          isNative: true,
          cancelled: true,
        };
      }

      return {
        path: res.path,
        filename: res.filename,
        sha256: res.sha256,
        bytesWritten: res.bytes_written,
        isNative: true,
        cancelled: false,
      };
    } catch (err) {
      // Requisito mandatorio: NUNCA usar fallback de navegador en Tauri si falla el guardado nativo.
      throw new Error(
        `Error al exportar archivo nativo: ${err instanceof Error ? err.message : String(err)}`
      );
    }
  }

  // Fallback exclusivamente para desarrollo en navegador (Vite web)
  const sha256 = await computeSha256(content);
  const blob =
    typeof content === 'string'
      ? new Blob([content], { type: mimeType })
      : new Blob([content], { type: mimeType });
  saveAs(blob, filename);

  return {
    path: `Descargas / ${filename}`,
    filename,
    sha256,
    bytesWritten:
      typeof content === 'string'
        ? new TextEncoder().encode(content).length
        : content.byteLength,
    isNative: false,
    cancelled: false,
  };
}

export async function openExportedFile(path: string): Promise<void> {
  if (isTauriEnvironment()) {
    const { invoke } = await import('@tauri-apps/api/core');
    await invoke('open_file_native', { path });
  }
}

export async function showExportedFileInFolder(path: string): Promise<void> {
  if (isTauriEnvironment()) {
    const { invoke } = await import('@tauri-apps/api/core');
    await invoke('show_in_folder_native', { path });
  }
}
