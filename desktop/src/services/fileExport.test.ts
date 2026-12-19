import { afterEach, beforeEach, expect, it, vi } from 'vitest';
import { save } from '@tauri-apps/plugin-dialog';
import { readFile, writeFile } from '@tauri-apps/plugin-fs';
import { invoke } from '@tauri-apps/api/core';
import { exportFile } from './fileExport';

vi.mock('@tauri-apps/plugin-dialog', () => ({ save: vi.fn() }));
vi.mock('@tauri-apps/plugin-fs', () => ({ readFile: vi.fn(), writeFile: vi.fn() }));
vi.mock('@tauri-apps/api/core', () => ({ invoke: vi.fn() }));

beforeEach(() => {
  Object.defineProperty(window, '__TAURI_INTERNALS__', { value: {}, configurable: true });
  vi.spyOn(navigator, 'userAgent', 'get').mockReturnValue('Android');
  vi.stubGlobal('crypto', {
    subtle: {
      digest: (_algorithm: string, data: Uint8Array) => {
        const result = new Uint8Array(32);
        data.forEach((byte, index) => {
          result[index % result.length] ^= byte;
        });
        return Promise.resolve(result.buffer);
      },
    },
  });
});
afterEach(() => {
  Reflect.deleteProperty(window, '__TAURI_INTERNALS__');
  vi.clearAllMocks();
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
});

it('guarda en el destino seleccionado y verifica los bytes leídos', async () => {
  const bytes = new TextEncoder().encode('documento de prueba');
  vi.mocked(save).mockResolvedValue('content://documents/1');
  vi.mocked(writeFile).mockResolvedValue();
  vi.mocked(readFile).mockResolvedValue(bytes);
  const result = await exportFile('cotizacion.pdf', bytes, 'application/pdf');
  expect(writeFile).toHaveBeenCalledWith('content://documents/1', bytes);
  expect(readFile).toHaveBeenCalledWith('content://documents/1');
  expect(result.bytesWritten).toBe(bytes.byteLength);
  expect(result.sha256).toHaveLength(64);
  expect(result.isNative).toBe(true);
});

it('no confirma la exportación cuando el contenido leído no coincide', async () => {
  vi.mocked(save).mockResolvedValue('content://documents/1');
  vi.mocked(writeFile).mockResolvedValue();
  vi.mocked(readFile).mockResolvedValue(new Uint8Array([1]));
  await expect(
    exportFile('cotizacion.pdf', new Uint8Array([2]), 'application/pdf')
  ).rejects.toThrow('No se pudo verificar');
});

it('respeta la cancelación sin escribir ningún archivo', async () => {
  vi.mocked(save).mockResolvedValue(null);
  const result = await exportFile('cotizacion.pdf', 'contenido', 'application/pdf');
  expect(result.cancelled).toBe(true);
  expect(writeFile).not.toHaveBeenCalled();
});

it('rechaza rutas que no provienen del selector Android', async () => {
  vi.mocked(save).mockResolvedValue('/sdcard/archivo.pdf');
  await expect(exportFile('cotizacion.pdf', 'contenido', 'application/pdf')).rejects.toThrow(
    'destino autorizado'
  );
  expect(writeFile).not.toHaveBeenCalled();
});

it('conserva el diálogo nativo existente en Windows', async () => {
  vi.spyOn(navigator, 'userAgent', 'get').mockReturnValue('Windows');
  vi.mocked(invoke).mockResolvedValue({
    path: 'C:\\documento.pdf',
    filename: 'documento.pdf',
    sha256: 'abc',
    bytes_written: 3,
    cancelled: false,
  });
  const result = await exportFile('documento.pdf', 'abc', 'application/pdf');
  expect(invoke).toHaveBeenCalledWith(
    'export_file_dialog_native',
    expect.objectContaining({ defaultName: 'documento.pdf' })
  );
  expect(save).not.toHaveBeenCalled();
  expect(result.path).toBe('C:\\documento.pdf');
});
