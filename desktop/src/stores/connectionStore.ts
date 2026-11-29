import { create } from 'zustand';
import { persist } from 'zustand/middleware';

interface ConnectionState {
  isConnected: boolean;
  isConnecting: boolean;
  lastSync: Date | null;
  serverVersion: string | null;
  clientVersion: string;
  error: string | null;
  setConnected: (connected: boolean) => void;
  setConnecting: (connecting: boolean) => void;
  setLastSync: (date: Date) => void;
  setServerVersion: (version: string) => void;
  setError: (error: string | null) => void;
  reset: () => void;
}

export const useConnectionStore = create<ConnectionState>()(
  persist(
    (set) => ({
      isConnected: false,
      isConnecting: false,
      lastSync: null,
      serverVersion: null,
      clientVersion: '1.8.0-rc5',
      error: null,
      setConnected: (connected) =>
        set({ isConnected: connected, error: connected ? null : 'Desconectado' }),
      setConnecting: (connecting) => set({ isConnecting: connecting }),
      setLastSync: (date) => set({ lastSync: date }),
      setServerVersion: (version) => set({ serverVersion: version }),
      setError: (error) => set({ error, isConnected: false }),
      reset: () =>
        set({
          isConnected: false,
          isConnecting: false,
          lastSync: null,
          serverVersion: null,
          error: null,
        }),
    }),
    {
      name: 'sef-connection',
      partialize: (state) => ({ clientVersion: state.clientVersion }),
    }
  )
);
