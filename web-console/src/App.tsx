import { App as AntdApp, ConfigProvider } from 'antd';
import enUS from 'antd/locale/en_US';
import { Navigate, Route, BrowserRouter as Router, Routes } from 'react-router-dom';
import { session } from './api/client';
import { AdminLayout } from './layout/AdminLayout';
import { BotsPage } from './pages/admin/BotsPage';
import { ConfigPage } from './pages/admin/ConfigPage';
import { LoginPage } from './pages/admin/LoginPage';
import { PromptsPage } from './pages/admin/PromptsPage';
import { ToolsPage } from './pages/admin/ToolsPage';

function RequireAuth({ children }: { children: React.ReactNode }) {
  if (!session.token) return <Navigate to="/login" replace />;
  return <>{children}</>;
}

export function App() {
  return (
    <ConfigProvider locale={enUS} theme={{ token: { colorPrimary: '#0B5FFF' } }}>
      <AntdApp>
        <Router>
          <Routes>
            <Route path="/login" element={<LoginPage />} />
            <Route
              path="/"
              element={
                <RequireAuth>
                  <AdminLayout />
                </RequireAuth>
              }
            >
              <Route index element={<Navigate to="/configs" replace />} />
              <Route path="configs" element={<ConfigPage />} />
              <Route path="bots" element={<BotsPage />} />
              <Route path="prompts" element={<PromptsPage />} />
              <Route path="tools" element={<ToolsPage />} />
            </Route>
            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
        </Router>
      </AntdApp>
    </ConfigProvider>
  );
}