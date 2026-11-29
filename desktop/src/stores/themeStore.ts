import { create } from 'zustand';
import { persist } from 'zustand/middleware';

interface ThemeState {
  theme: 'light' | 'dark' | 'system';
  tableDensity: 'compact' | 'comfortable' | 'spacious';
  animationsEnabled: boolean;
  transparencyEnabled: boolean;
  notificationsEnabled: boolean;
  sidebarCollapsed: boolean;
  setTheme: (theme: 'light' | 'dark' | 'system') => void;
  setTableDensity: (density: 'compact' | 'comfortable' | 'spacious') => void;
  setAnimationsEnabled: (enabled: boolean) => void;
  setTransparencyEnabled: (enabled: boolean) => void;
  setNotificationsEnabled: (enabled: boolean) => void;
  setSidebarCollapsed: (collapsed: boolean) => void;
  toggleSidebar: () => void;
}

// Ensure dark class is applied immediately on script evaluation
if (typeof document !== 'undefined') {
  try {
    const raw = localStorage.getItem('sef-codex-atelier-theme');
    let isDark = true;
    if (raw) {
      const parsed = JSON.parse(raw) as { state?: { theme?: string } };
      if (parsed.state?.theme === 'light') isDark = false;
      if (parsed.state?.theme === 'system') {
        isDark = window.matchMedia('(prefers-color-scheme: dark)').matches;
      }
    }
    if (isDark) {
      document.documentElement.classList.add('dark');
    } else {
      document.documentElement.classList.remove('dark');
    }
  } catch {
    document.documentElement.classList.add('dark');
  }
}

export const useThemeStore = create<ThemeState>()(
  persist(
    (set, get) => ({
      theme: 'dark',
      tableDensity: 'comfortable',
      animationsEnabled: true,
      transparencyEnabled: true,
      notificationsEnabled: true,
      sidebarCollapsed: true,
      setTheme: (theme) => {
        set({ theme });
        if (
          theme === 'dark' ||
          (theme === 'system' && window.matchMedia('(prefers-color-scheme: dark)').matches)
        ) {
          document.documentElement.classList.add('dark');
        } else {
          document.documentElement.classList.remove('dark');
        }
      },
      setTableDensity: (density) => set({ tableDensity: density }),
      setAnimationsEnabled: (enabled) => set({ animationsEnabled: enabled }),
      setTransparencyEnabled: (enabled) => set({ transparencyEnabled: enabled }),
      setNotificationsEnabled: (enabled) => set({ notificationsEnabled: enabled }),
      setSidebarCollapsed: (collapsed) => set({ sidebarCollapsed: collapsed }),
      toggleSidebar: () => set({ sidebarCollapsed: !get().sidebarCollapsed }),
    }),
    {
      name: 'sef-codex-atelier-theme',
    }
  )
);
