import { act, cleanup, render, screen } from '@testing-library/react';
import { afterEach, expect, it, vi } from 'vitest';
import { useToastStore } from '../../hooks/useToast';
import { GlassToastContainer } from './GlassToast';

vi.mock('../../theme/motion', () => ({
  fluidMotion: { leading: 0.24, ease: [0.22, 1, 0.36, 1] },
  useReducedAppMotion: () => true,
}));

afterEach(() => { cleanup(); useToastStore.setState({ toasts: [] }); });

it('muestra los errores centrados arriba y permite cerrarlos', () => {
  render(<GlassToastContainer />);
  act(() => useToastStore.getState().addToast({ type: 'error', message: 'Revisa la fecha' }));
  const alert = screen.getByRole('alert');
  expect(alert).toHaveTextContent('Revisa la fecha');
  expect(alert.parentElement).toHaveClass('top-4', 'inset-x-0', 'mx-auto');
  act(() => screen.getByRole('button', { name: 'Cerrar notificación' }).click());
  expect(useToastStore.getState().toasts).toHaveLength(0);
});
