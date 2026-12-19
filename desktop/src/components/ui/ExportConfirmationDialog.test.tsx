import { cleanup, fireEvent, render, screen } from '@testing-library/react';
import { afterEach, expect, it, vi } from 'vitest';
import { openExportedFile, showExportedFileInFolder } from '../../services/fileExport';
import { ExportConfirmationDialog } from './ExportConfirmationDialog';

vi.mock('../../services/fileExport', () => ({ openExportedFile: vi.fn(), showExportedFileInFolder: vi.fn() }));

afterEach(() => { cleanup(); vi.resetAllMocks(); vi.restoreAllMocks(); });

const result = { path: 'C:\\cotizacion.pdf', filename: 'cotizacion.pdf', sha256: 'abc', bytesWritten: 3, isNative: true };

it('avisa si no se puede abrir el PDF y permite reintentar', async () => {
  vi.mocked(openExportedFile).mockRejectedValueOnce(new Error('sin aplicación')).mockResolvedValueOnce();
  render(<ExportConfirmationDialog isOpen onClose={() => {}} result={result} />);
  fireEvent.click(screen.getByRole('button', { name: 'Abrir Archivo' }));
  expect(await screen.findByRole('alert')).toHaveTextContent('No se pudo abrir');
  fireEvent.click(screen.getByRole('button', { name: 'Abrir Archivo' }));
  expect(openExportedFile).toHaveBeenCalledTimes(2);
  expect(screen.queryByRole('alert')).not.toBeInTheDocument();
});

it('avisa si falla la carpeta y conserva la ruta del archivo', async () => {
  vi.mocked(showExportedFileInFolder).mockRejectedValueOnce(new Error('no disponible'));
  render(<ExportConfirmationDialog isOpen onClose={() => {}} result={result} />);
  fireEvent.click(screen.getByRole('button', { name: 'Mostrar en Carpeta' }));
  expect(await screen.findByRole('alert')).toHaveTextContent('ruta indicada');
  expect(screen.getByText(result.path)).toBeInTheDocument();
});

it('no afirma que copió la huella cuando falla el portapapeles', async () => {
  Object.defineProperty(navigator, 'clipboard', { value: { writeText: vi.fn().mockRejectedValueOnce(new Error('sin permiso')) }, configurable: true });
  render(<ExportConfirmationDialog isOpen onClose={() => {}} result={result} />);
  fireEvent.click(screen.getByRole('button', { name: 'Copiar SHA-256' }));
  expect(await screen.findByRole('alert')).toHaveTextContent('seleccionarla y copiarla manualmente');
  expect(screen.queryByText('Copiado')).not.toBeInTheDocument();
  Reflect.deleteProperty(navigator, 'clipboard');
});
