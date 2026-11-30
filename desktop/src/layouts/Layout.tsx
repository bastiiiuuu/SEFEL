import { useOutlet, NavLink, useLocation } from 'react-router-dom';
import {
  Building2,
  FileText,
  Box,
  Hammer,
  Calculator,
  BarChart3,
  Settings,
  LogOut,
  ChevronLeft,
  Shield,
  LayoutDashboard,
  Users,
  Sun,
  Moon,
} from 'lucide-react';
import { AnimatePresence, motion, useReducedMotion } from 'motion/react';
import { useAuth } from '../hooks/useAuth';
import { useThemeStore } from '../stores/themeStore';
import { useQuery } from '@tanstack/react-query';
import { healthCheck } from '../services/api';
import { GlassToastContainer } from '../components/ui/GlassToast';
import { ElasticIndicator } from '../components/ui/ElasticIndicator';
import { useRef } from 'react';
import type { Permissions } from '../types/api';
interface NavItem {
  name: string;
  href: string;
  icon: typeof LayoutDashboard;
  permission?: keyof Permissions;
  badge?: string;
}

const navigation: NavItem[] = [
  { name: 'Dashboard', href: '/dashboard', icon: LayoutDashboard, permission: 'business' },
  { name: 'Proyectos', href: '/projects', icon: Building2, permission: 'business' },
  { name: 'Presupuestos', href: '/budgets', icon: FileText, permission: 'business' },
  { name: 'Contactos', href: '/contacts', icon: Users, permission: 'business' },
  { name: 'Recursos', href: '/resources', icon: Box, permission: 'business' },
  { name: 'Partidas', href: '/items', icon: Hammer, permission: 'business' },
  { name: 'APU', href: '/apu', icon: Calculator, permission: 'business' },
  { name: 'Reportes', href: '/reports', icon: BarChart3, permission: 'business' },
  { name: 'Administración', href: '/admin', icon: Shield, permission: 'security' },
  { name: 'Configuración', href: '/settings', icon: Settings },
];

const routeMeta: Record<string, { title: string; subtitle: string; category: string }> = {
  '/dashboard': {
    title: 'Dashboard Ejecutivo',
    subtitle: 'Métricas clave y control financiero general',
    category: 'General',
  },
  '/projects': {
    title: 'Proyectos y Control Financiero',
    subtitle: 'Gestión de obras, asignaciones, gastos y compromisos',
    category: 'Gestión',
  },
  '/budgets': {
    title: 'Presupuestos y Cubicaciones',
    subtitle: 'Elaboración, cubicación y emisión oficial de ofertas',
    category: 'Gestión',
  },
  '/contacts': {
    title: 'Clientes y Proveedores',
    subtitle: 'Directorio empresarial y validación de RUT',
    category: 'Gestión',
  },
  '/resources': {
    title: 'Recursos e Insumos',
    subtitle: 'Catálogo de materiales, mano de obra y equipos',
    category: 'Catálogo',
  },
  '/items': {
    title: 'Partidas Constructivas',
    subtitle: 'Catálogo de partidas y unidades de medida',
    category: 'Catálogo',
  },
  '/apu': {
    title: 'Análisis de Precios Unitarios',
    subtitle: 'Estructuración de costos unitarios y rendimientos',
    category: 'Catálogo',
  },
  '/reports': {
    title: 'Reportes y Estadísticas',
    subtitle: 'Reportes financieros, operacionales y exportación',
    category: 'Análisis',
  },
  '/admin': {
    title: 'Administración y Seguridad',
    subtitle: 'Gestión de trabajadores, roles y registro de auditoría',
    category: 'Sistema',
  },
  '/settings': {
    title: 'Configuración del Sistema',
    subtitle: 'Preferencias visuales, densidad y modo de visualización',
    category: 'Sistema',
  },
};

export function Layout() {
  const {
    sidebarCollapsed,
    toggleSidebar,
    theme,
    setTheme,
    animationsEnabled,
    transparencyEnabled,
  } = useThemeStore();
  const { user, permissions, logout } = useAuth();
  const health = useQuery({
    queryKey: ['codex-server-health'],
    queryFn: healthCheck,
    refetchInterval: 30000,
    retry: false,
  });
  const isConnected = health.isSuccess && health.data.compatible;
  const isConnecting = health.isPending;
  const error = health.isError || (health.isSuccess && !health.data.compatible);
  const location = useLocation();
  const outlet = useOutlet();
  const nav = useRef<HTMLElement>(null);
  const reduced = useReducedMotion() || !animationsEnabled;
  const meta = routeMeta[location.pathname];
  const links = navigation.filter((item) => {
    if (
      user?.role === 'Jefe de Terreno' &&
      ['/dashboard', '/budgets', '/reports'].includes(item.href)
    ) {
      return false;
    }
    return !item.permission || permissions[item.permission];
  });
  return (
    <div
      className={`codex-workspace ${sidebarCollapsed ? 'is-compact' : ''} ${transparencyEnabled ? '' : 'is-opaque'}`}
      data-motion={reduced ? 'reduced' : 'full'}
    >
      <GlassToastContainer />
      <aside className="codex-sidebar" aria-label="Menú de SEFEL">
        <div className="codex-brand">
          <img src="/logo.png" alt="SEFEL" />
          <div>
            <strong>SEFEL</strong>
            <span>Ingeniería y construcción</span>
          </div>
        </div>
        <button
          className="codex-collapse"
          onClick={toggleSidebar}
          aria-expanded={!sidebarCollapsed}
          aria-label={sidebarCollapsed ? 'Expandir menú' : 'Colapsar menú'}
        >
          <ChevronLeft size={16} />
        </button>
        <nav ref={nav} className="codex-nav" aria-label="Navegación principal">
          <ElasticIndicator
            container={nav}
            activeKey={location.pathname}
            compact={sidebarCollapsed}
            reduced={reduced}
          />
          {links.map((item) => (
            <NavLink
              key={item.href}
              to={item.href}
              title={item.name}
              className={({ isActive }) => `codex-nav-link ${isActive ? 'is-active' : ''}`}
            >
              <item.icon size={19} />
              <span>{item.name === 'Dashboard' ? 'Vista general' : item.name}</span>
            </NavLink>
          ))}
        </nav>
        <div className="codex-profile">
          <span className="codex-avatar">{user?.name.slice(0, 2).toUpperCase()}</span>
          <div>
            <strong>{user?.name}</strong>
            <small>{user?.role}</small>
          </div>
          <button onClick={() => void logout()} title="Cerrar sesión" aria-label="Cerrar sesión">
            <LogOut size={17} />
          </button>
        </div>
      </aside>
      <div className="codex-content">
        <header className="codex-topbar">
          <div>
            <span className="codex-context">SEFEL / {meta?.category}</span>
            <strong>
              {links.find((link) => link.href === location.pathname)?.name === 'Dashboard'
                ? 'Vista general'
                : links.find((link) => link.href === location.pathname)?.name}
            </strong>
          </div>
          <div className="codex-utilities">
            <span className="codex-top-user">{user?.name}</span>
            <span role="status" className={`codex-connection ${isConnected ? 'connected' : ''}`}>
              <i />
              {isConnecting
                ? 'Conectando…'
                : isConnected
                  ? 'Conectado'
                  : error
                    ? 'Sin conexión'
                    : 'Conexión sin verificar'}
            </span>
            <button
              aria-label="Cambiar tema visual"
              onClick={() => setTheme(theme === 'dark' ? 'light' : 'dark')}
              title="Cambiar tema"
            >
              {theme === 'dark' ? <Sun size={18} /> : <Moon size={18} />}
            </button>
          </div>
        </header>
        <main className="codex-main">
          <AnimatePresence initial={false} mode="popLayout">
            <motion.div
              key={location.pathname}
              initial={reduced ? false : { opacity: 0, y: 8 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, pointerEvents: 'none' }}
              transition={{ duration: reduced ? 0 : 0.18 }}
            >
              {outlet}
            </motion.div>
          </AnimatePresence>
        </main>
        <footer className="codex-footer">
          <span>SEFEL · Ingeniería y construcción</span>
          <span>SEFEL 2.0</span>
        </footer>
      </div>
    </div>
  );
}
