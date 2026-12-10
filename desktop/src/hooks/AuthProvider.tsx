import { useQueryClient } from '@tanstack/react-query';
import { useState, useEffect, useRef, type ReactNode } from 'react';
import type { UserRole, Permissions } from '../types/api';
import { getPermissionsForRole } from '../types/api';
import { AuthContext } from './AuthContext';
import * as api from '../services/api';

const defaultPermissions: Permissions = {
  security: false,
  business: false,
  catalog: false,
  backup: false,
  company: false,
};

export function AuthProvider({ children }: { children: ReactNode }) {
  const queryClient = useQueryClient();
  const [user, setUser] = useState<{ name: string; role: UserRole } | null>(null);
  const [token, setToken] = useState<string | null>(null);
  const [isLoading, setIsLoading] = useState(false);
  const sessionGeneration = useRef(0);
  const closingSession = useRef(false);

  useEffect(() => {
    localStorage.removeItem('sefel_token');
    localStorage.removeItem('sefel_user');
    const expire = () => {
      sessionGeneration.current += 1;
      setUser(null);
      setToken(null);
      api.setAuthToken(null);
      queryClient.clear();
    };
    window.addEventListener('sefel-session-expired', expire);
    return () => window.removeEventListener('sefel-session-expired', expire);
  }, [queryClient]);

  const login = async (name: string, password: string, secondFactor?: string) => {
    if (closingSession.current) throw new Error('Espere a que termine el cierre de sesión.');
    setIsLoading(true);
    try {
      const data = await api.login({ name, password, second_factor: secondFactor || undefined });
      api.setAuthToken(data.token);
      const role = await api.getRole();
      if (
        role !== 'Administrador principal' &&
        role !== 'Administrador' &&
        role !== 'Cargo Mayor' &&
        role !== 'Jefe de Terreno'
      ) {
        throw new Error('El servidor no confirmó un perfil válido.');
      }
      queryClient.clear();
      sessionGeneration.current += 1;
      setToken(data.token);
      const userData = { name: data.account || name, role };
      setUser(userData);
    } catch (error) {
      await api.logout().catch(() => undefined);
      api.setAuthToken(null);
      setUser(null);
      setToken(null);
      queryClient.clear();
      throw error;
    } finally {
      setIsLoading(false);
    }
  };

  const logout = async () => {
    if (closingSession.current) return;
    closingSession.current = true;
    const closingGeneration = sessionGeneration.current;
    setIsLoading(true);
    try {
      await api.logout();
    } catch {
      // ignore logout network errors
    } finally {
      closingSession.current = false;
      if (sessionGeneration.current === closingGeneration) {
        sessionGeneration.current += 1;
        setUser(null);
        setToken(null);
        api.setAuthToken(null);
        localStorage.removeItem('sefel_token');
        localStorage.removeItem('sefel_user');
        queryClient.clear();
        setIsLoading(false);
      }
    }
  };

  const setAuth = (userData: { name: string; role: UserRole }, newToken: string) => {
    sessionGeneration.current += 1;
    setIsLoading(false);
    setUser(userData);
    setToken(newToken);
    api.setAuthToken(newToken);
    queryClient.clear();
  };

  const permissions = user ? getPermissionsForRole(user.role) : defaultPermissions;

  return (
    <AuthContext.Provider
      value={{
        user,
        token,
        permissions,
        isAuthenticated: !!user && !!token,
        isLoading,
        login,
        logout,
        setAuth,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}
