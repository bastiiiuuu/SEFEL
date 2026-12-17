import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { useToastStore } from './useToast';

describe('duración de mensajes', () => {
  beforeEach(() => { vi.useFakeTimers(); useToastStore.setState({ toasts: [] }); });
  afterEach(() => { vi.clearAllTimers(); vi.useRealTimers(); });

  it('mantiene las confirmaciones siete segundos y los errores hasta descartarlos', () => {
    useToastStore.getState().addToast({ message: 'Guardado', type: 'success' });
    useToastStore.getState().addToast({ message: 'No se pudo guardar', type: 'error' });
    vi.advanceTimersByTime(6999);
    expect(useToastStore.getState().toasts).toHaveLength(2);
    vi.advanceTimersByTime(1);
    expect(useToastStore.getState().toasts.map((toast) => toast.message)).toEqual(['No se pudo guardar']);
    vi.advanceTimersByTime(60000);
    const [error] = useToastStore.getState().toasts;
    useToastStore.getState().removeToast(error.id);
    expect(useToastStore.getState().toasts).toHaveLength(0);
  });
});
