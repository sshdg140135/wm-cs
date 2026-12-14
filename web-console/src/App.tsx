import { App as AntdApp, ConfigProvider } from 'antd';
import enUS from 'antd/locale/en_US';
import { Navigate, Route, BrowserRouter as Router, Routes } from 'react-router-dom';
import { session } from './api/client';
import { AdminLayout } from './layout/AdminLayout';
import { AiSettingsPage } from './pages/admin/AiSettingsPage';
import { ArticlesPage } from './pages/admin/ArticlesPage';
import { BotsPage } from './pages/admin/BotsPage';
import { ConfigPage } from './pages/admin/ConfigPage';
import { FaqPage } from './pages/admin/FaqPage';
import { LoginPage } from './pages/admin/LoginPage';
import { PromptsPage } from './pages/admin/PromptsPage';
import { ToolsPage } from './pages/admin/ToolsPage';
import { UnansweredPage } from './pages/admin/UnansweredPage';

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
              <Route path="ai-settings" element={<AiSettingsPage />} />
              <Route path="bots" element={<BotsPage />} />
              <Route path="prompts" element={<PromptsPage />} />
              <Route path="tools" element={<ToolsPage />} />
              <Route path="kb/articles" element={<ArticlesPage />} />
              <Route path="kb/faq" element={<FaqPage />} />
              <Route path="kb/unanswered" element={<UnansweredPage />} />
            </Route>
            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
        </Router>
      </AntdApp>
    </ConfigProvider>
  );
}