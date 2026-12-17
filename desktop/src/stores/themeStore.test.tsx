import { act, renderHook } from '@testing-library/react';
import { expect, it, vi } from 'vitest';

it('actualiza el tema del sistema y la clase de la interfaz sin reiniciar', async () => {
  vi.resetModules();
  let dark = false;
  const listeners = new Set<(event: MediaQueryListEvent) => void>();
  const query = {
    get matches() { return dark; },
    media: '(prefers-color-scheme: dark)',
    addEventListener: (_type: string, cb: (event: MediaQueryListEvent) => void) => listeners.add(cb),
    removeEventListener: (_type: string, cb: (event: MediaQueryListEvent) => void) => listeners.delete(cb),
  };
  const match = vi.spyOn(window, 'matchMedia').mockReturnValue(query as unknown as MediaQueryList);
  try {
    const { useDarkTheme, useThemeStore } = await import('./themeStore');
    act(() => useThemeStore.getState().setTheme('system'));
    const { result, unmount } = renderHook(() => useDarkTheme());
    expect(result.current).toBe(false);
    expect(document.documentElement).not.toHaveClass('dark');
    act(() => {
      dark = true;
      listeners.forEach((listener) => listener({ matches: true } as MediaQueryListEvent));
    });
    expect(result.current).toBe(true);
    expect(document.documentElement).toHaveClass('dark');
    act(() => useThemeStore.getState().setTheme('light'));
    expect(result.current).toBe(false);
    expect(document.documentElement).not.toHaveClass('dark');
    unmount();
  } finally {
    match.mockRestore();
  }
});
