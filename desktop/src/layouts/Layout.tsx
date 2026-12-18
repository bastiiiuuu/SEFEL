import { GlobalSearch } from '../components/ui/GlobalSearch';
import { ContextHelp } from '../components/ui/ContextHelp';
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
import { animate, AnimatePresence, motion, useIsPresent, useMotionValue } from 'motion/react';
import { useAuth } from '../hooks/useAuth';
import { useThemeStore } from '../stores/themeStore';
import { useQuery } from '@tanstack/react-query';
import { healthCheck } from '../services/api';
import { GlassToastContainer } from '../components/ui/GlassToast';
import { ElasticIndicator } from '../components/ui/ElasticIndicator';
import { useLayoutEffect, useRef, type CSSProperties, type ReactNode } from 'react';
import type { Permissions } from '../types/api';
import { fluidMotion, useReducedAppMotion } from '../theme/motion';

function ModuleSurface({ children }: { children: ReactNode }) {
  const active = useIsPresent();
  return (
    <motion.div
      className="codex-module"
      data-exiting={!active || undefined}
      inert={!active}
      aria-hidden={!active || undefined}
      initial={{ opacity: 0.25, y: 6 }}
      animate={{ opacity: 1, y: 0 }}
      exit={{
        opacity: 0,
        y: -4,
        transition: { duration: fluidMotion.moduleExit, ease: fluidMotion.ease },
      }}
      transition={{ duration: fluidMotion.module, ease: fluidMotion.ease }}
    >
      {children}
    </motion.div>
  );
}
interface NavItem {
  name: string;
  href: string;
  icon: typeof LayoutDashboard;
  permission?: keyof Permissions;
  badge?: string;
}

const navigation: NavItem[] = [
  { name: 'Vista general', href: '/dashboard', icon: LayoutDashboard, permission: 'business' },
  { name: 'Presupuestos', href: '/budgets', icon: FileText, permission: 'business' },
  { name: 'Contactos', href: '/contacts', icon: Users, permission: 'business' },
  { name: 'Recursos', href: '/resources', icon: Box, permission: 'business' },
  { name: 'APU', href: '/apu', icon: Calculator, permission: 'business' },
  { name: 'Partidas', href: '/items', icon: Hammer, permission: 'business' },
  { name: 'Proyectos', href: '/projects', icon: Building2, permission: 'business' },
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
  const { sidebarCollapsed, toggleSidebar, theme, setTheme, transparencyEnabled } = useThemeStore();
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
  const content = useRef<HTMLDivElement>(null);
  const previousRail = useRef<number | null>(null);
  const contentX = useMotionValue(0);
  const reduced = useReducedAppMotion();
  useLayoutEffect(() => {
    const node = content.current;
    if (!node) return;
    const offset = node.offsetLeft;
    const previous = previousRail.current;
    previousRail.current = offset;
    if (previous === null || reduced) {
      contentX.jump(0);
      return;
    }
    // Apply the final width once and animate only the visual offset.
    contentX.set(contentX.get() + previous - offset);
    const travel = animate(contentX, 0, { duration: fluidMotion.rail, ease: fluidMotion.ease });
    return () => travel.stop();
  }, [sidebarCollapsed, reduced, contentX]);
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
      style={
        {
          '--cx-rail-time': `${fluidMotion.rail}s`,
          '--cx-micro-time': `${fluidMotion.micro}s`,
        } as CSSProperties
      }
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
          <ElasticIndicator container={nav} activeKey={location.pathname} reduced={reduced} />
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
      <motion.div ref={content} className="codex-content" style={{ x: contentX }}>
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
            <ContextHelp pathname={location.pathname === '/' && user?.role === 'Administrador' ? '/admin' : location.pathname} />
            {permissions.business && <GlobalSearch key={user?.name} />}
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
          {reduced ? (
            outlet
          ) : (
            <AnimatePresence
              key={JSON.stringify([user?.name, user?.role, permissions])}
              initial={false}
            >
              <ModuleSurface key={location.pathname}>{outlet}</ModuleSurface>
            </AnimatePresence>
          )}
        </main>
        <footer className="codex-footer">
          <span>SEFEL · Ingeniería y construcción</span>
          <span>SEFEL 2.0</span>
        </footer>
      </motion.div>
    </div>
  );
}
