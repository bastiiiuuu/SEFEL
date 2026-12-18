import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { afterEach, expect, it, vi } from 'vitest';
import { ProjectAttachments } from './ProjectAttachments';
import { listProjectAttachments, uploadProjectAttachment } from '../../services/api';

vi.mock('../../services/api', () => ({
  listProjectAttachments: vi.fn(),
  uploadProjectAttachment: vi.fn(),
  downloadProjectAttachment: vi.fn(),
}));
afterEach(() => {
  cleanup();
  vi.resetAllMocks();
});

it('permite seleccionar una fotografía y cargarla en el proyecto indicado', async () => {
  vi.mocked(listProjectAttachments).mockResolvedValue([]);
  vi.mocked(uploadProjectAttachment).mockResolvedValue({ id: 4 });
  render(
    <QueryClientProvider client={new QueryClient()}>
      <ProjectAttachments projectId={3} />
    </QueryClientProvider>
  );
  fireEvent.click(screen.getByRole('button', { name: 'Documentos de obra' }));
  await screen.findByText('No hay archivos registrados.');
  const camera = screen.getByLabelText('Tomar fotografía');
  expect(camera).toHaveAttribute('capture', 'environment');
  const photo = new File(['imagen'], 'obra.jpg', { type: 'image/jpeg' });
  fireEvent.change(camera, { target: { files: [photo] } });
  expect(screen.getByText('Archivo seleccionado: obra.jpg')).toBeInTheDocument();
  fireEvent.click(screen.getByRole('button', { name: 'Subir archivo' }));
  await waitFor(() => expect(uploadProjectAttachment).toHaveBeenCalledWith(3, photo, undefined));
  expect(await screen.findByText('Archivo guardado.')).toBeInTheDocument();
});
