import { createContext } from 'react';
import type { UserRole, Permissions } from '../types/api';

export interface AuthContextType {
  user: { name: string; role: UserRole } | null;
  token: string | null;
  permissions: Permissions;
  isAuthenticated: boolean;
  isLoading: boolean;
  login: (name: string, password: string, secondFactor?: string) => Promise<void>;
  logout: () => Promise<void>;
  setAuth: (user: { name: string; role: UserRole }, token: string) => void;
}

export const AuthContext = createContext<AuthContextType | undefined>(undefined);
