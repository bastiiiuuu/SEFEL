import { cleanup, fireEvent, render, screen } from '@testing-library/react';
import { afterEach, expect, it, vi } from 'vitest';
import { getDocumentBytes } from '../services/api';
import BudgetPdfPreview from './BudgetPdfPreview';

vi.mock('../services/api', () => ({ getDocumentBytes: vi.fn() }));
afterEach(() => { cleanup(); vi.resetAllMocks(); });

it('avisa si no puede cargar el documento y permite cerrar', async () => {
  vi.mocked(getDocumentBytes).mockRejectedValueOnce(new Error('sin conexión'));
  const close = vi.fn();
  render(<BudgetPdfPreview budgetId={7} onClose={close} />);
  expect(await screen.findByRole('alert')).toHaveTextContent('No se pudo abrir el PDF');
  fireEvent.click(screen.getByRole('button', { name: 'Cerrar diálogo' }));
  expect(close).toHaveBeenCalledOnce();
});
