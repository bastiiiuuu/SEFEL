import { StrictMode } from 'react';
import { createRoot } from 'react-dom/client';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { BrowserRouter } from 'react-router-dom';
import { AuthProvider } from './hooks/AuthProvider';
import './index.css';
import App from './App.tsx';

const liveQueryKeys = new Set([
  'resources', 'contacts', 'items', 'item_apus', 'item_cost', 'apus', 'apu_breakdown',
  'apu_cost', 'budgets', 'projects', 'active_project_financials', 'cost_summary',
  'expenses', 'commitments', 'worker-records', 'accounts', 'project-budget-links', 'budget-project',
]);

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: 1000 * 60 * 5, // 5 minutes
      gcTime: 1000 * 60 * 30, // 30 minutes
      retry: (failureCount, error: unknown) => {
        if (typeof error === 'object' && error !== null && 'status' in error) {
          const status = (error as { status: number }).status;
          if (status >= 400 && status < 500 && status !== 409 && status !== 429) {
            return false;
          }
        }
        return failureCount < 3;
      },
      retryDelay: (attemptIndex) => Math.min(1000 * 2 ** attemptIndex, 30000),
      refetchOnWindowFocus: (query) =>
        liveQueryKeys.has(String(query.queryKey[0])) ? 'always' : false,
      refetchInterval: (query) =>
        liveQueryKeys.has(String(query.queryKey[0])) ? 5000 : false,
      refetchIntervalInBackground: false,
      refetchOnReconnect: true,
    },
  },
});

const container = document.getElementById('root');
if (container) {
  createRoot(container).render(
    <StrictMode>
      <QueryClientProvider client={queryClient}>
        <BrowserRouter>
          <AuthProvider>
            <App />
          </AuthProvider>
        </BrowserRouter>
      </QueryClientProvider>
    </StrictMode>
  );
}

import './codex-ui.css';
