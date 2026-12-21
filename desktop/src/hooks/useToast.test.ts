import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { useToastStore } from './useToast';

describe('duración de mensajes', () => {
  beforeEach(() => { vi.useFakeTimers(); useToastStore.setState({ toasts: [] }); });
  afterEach(() => { vi.clearAllTimers(); vi.useRealTimers(); });

  it('mantiene las confirmaciones siete segundos y los errores diez segundos', () => {
    useToastStore.getState().addToast({ message: 'Guardado', type: 'success' });
    useToastStore.getState().addToast({ message: 'No se pudo guardar', type: 'error' });
    vi.advanceTimersByTime(6999);
    expect(useToastStore.getState().toasts).toHaveLength(2);
    vi.advanceTimersByTime(1);
    expect(useToastStore.getState().toasts.map((toast) => toast.message)).toEqual(['No se pudo guardar']);
    vi.advanceTimersByTime(2999);
    expect(useToastStore.getState().toasts).toHaveLength(1);
    vi.advanceTimersByTime(1);
    expect(useToastStore.getState().toasts).toHaveLength(0);
  });
});
