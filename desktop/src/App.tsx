import { Routes, Route, Navigate } from 'react-router-dom';
import { useIsPresent } from 'motion/react';
import { Layout } from './layouts/Layout';
import { LoginPage } from './pages/LoginPage';
import { DashboardPage } from './pages/DashboardPage';
import { ResourcesPage } from './pages/ResourcesPage';
import { ItemsPage } from './pages/ItemsPage';
import { APUPage } from './pages/APUPage';
import { BudgetsPage } from './pages/BudgetsPage';
import { ProjectsPage } from './pages/ProjectsPage';
import { ReportsPage } from './pages/ReportsPage';
import { AdminPage } from './pages/AdminPage';
import { SettingsPage } from './pages/SettingsPage';
import { ContactsPage } from './pages/ContactsPage';
import { useAuth } from './hooks/useAuth';

function ActiveRouteRedirect({ to }: { to: string }) {
  const isPresent = useIsPresent();
  return isPresent ? <Navigate to={to} replace /> : null;
}

function ProtectedRoute({ children }: { children: React.ReactNode }) {
  const { isAuthenticated, isLoading } = useAuth();

  if (isLoading) {
    return (
      <div className="glass-card flex h-screen items-center justify-center">
        <div className="h-12 w-12 animate-spin rounded-full border-4 border-red-600 border-t-transparent"></div>
      </div>
    );
  }

  if (!isAuthenticated) {
    return <LoginPage />;
  }

  return <>{children}</>;
}

function HomeRoute() {
  const { user } = useAuth();
  if (user?.role === 'Administrador') {
    return <ActiveRouteRedirect to="/admin" />;
  }
  if (user?.role === 'Jefe de Terreno') {
    return <ActiveRouteRedirect to="/projects" />;
  }
  return <DashboardPage />;
}

function AdminRoute() {
  const { permissions } = useAuth();
  if (!permissions.security) {
    return <ActiveRouteRedirect to="/dashboard" />;
  }
  return <AdminPage />;
}

function CatalogRoute({ children }: { children: React.ReactNode }) {
  const { permissions } = useAuth();
  if (!permissions.business) {
    return <Navigate to="/dashboard" replace />;
  }
  return <>{children}</>;
}

function CommercialRoute({ children }: { children: React.ReactNode }) {
  const { user, permissions } = useAuth();
  if (!permissions.business || user?.role === 'Jefe de Terreno') {
    return <ActiveRouteRedirect to="/" />;
  }
  return <>{children}</>;
}

function App() {
  return (
    <Routes>
      <Route path="/login" element={<LoginPage />} />
      <Route
        element={
          <ProtectedRoute>
            <Layout />
          </ProtectedRoute>
        }
      >
        <Route path="/" element={<HomeRoute />} />
        <Route path="/dashboard" element={<HomeRoute />} />
        <Route
          path="/resources"
          element={
            <CatalogRoute>
              <ResourcesPage />
            </CatalogRoute>
          }
        />
        <Route
          path="/items"
          element={
            <CatalogRoute>
              <ItemsPage />
            </CatalogRoute>
          }
        />
        <Route
          path="/apu"
          element={
            <CatalogRoute>
              <APUPage />
            </CatalogRoute>
          }
        />
        <Route
          path="/budgets"
          element={
            <CommercialRoute>
              <BudgetsPage />
            </CommercialRoute>
          }
        />
        <Route path="/contacts" element={<ContactsPage />} />
        <Route path="/projects" element={<ProjectsPage />} />
        <Route
          path="/reports"
          element={
            <CommercialRoute>
              <ReportsPage />
            </CommercialRoute>
          }
        />
        <Route path="/admin" element={<AdminRoute />} />
        <Route path="/settings" element={<SettingsPage />} />
      </Route>
    </Routes>
  );
}

export default App;
