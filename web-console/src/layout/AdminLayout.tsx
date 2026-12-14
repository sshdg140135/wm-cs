import {
  ApiOutlined,
  BookOutlined,
  DashboardOutlined,
  FileTextOutlined,
  LogoutOutlined,
  SettingOutlined,
  RobotOutlined,
  ThunderboltOutlined,
  ToolOutlined,
  UserOutlined,
} from '@ant-design/icons';
import { Avatar, Dropdown, Layout, Menu, Space, Typography } from 'antd';
import { Outlet, useLocation, useNavigate } from 'react-router-dom';
import { session } from '../api/client';

const { Sider, Header, Content } = Layout;

/** 管理后台外壳：侧边导航 + 顶栏（用户 / 退出）。后续切片往菜单里加页面即可。 */
export function AdminLayout() {
  const navigate = useNavigate();
  const location = useLocation();
  const user = session.user;

  const logout = () => {
    session.clear();
    navigate('/login', { replace: true });
  };

  return (
    <Layout style={{ minHeight: '100vh' }}>
      <Sider width={220} theme="dark">
        <div className="app-logo">
          <span className="app-logo-mark">WM</span>
          <span>WM-CS Admin</span>
        </div>
        <Menu
          theme="dark"
          mode="inline"
          selectedKeys={[location.pathname]}
          onClick={({ key }) => navigate(key)}
          items={[
            { key: '/configs', icon: <SettingOutlined />, label: 'Global Config' },
            { key: '/ai-settings', icon: <ThunderboltOutlined />, label: 'AI Settings' },
            { key: '/bots', icon: <RobotOutlined />, label: 'Bots' },
            { key: '/prompts', icon: <FileTextOutlined />, label: 'Prompts' },
            { key: '/tools', icon: <ToolOutlined />, label: 'Tools' },
            {
              key: 'kb',
              icon: <BookOutlined />,
              label: 'Knowledge',
              children: [
                { key: '/kb/articles', label: 'Articles' },
                { key: '/kb/faq', label: 'FAQ' },
                { key: '/kb/unanswered', label: 'Unanswered' },
              ],
            },
            { key: '/usage', icon: <DashboardOutlined />, label: 'Model Usage', disabled: true },
            { key: '/audit', icon: <ApiOutlined />, label: 'Audit Logs', disabled: true },
          ]}
        />
      </Sider>
      <Layout>
        <Header
          style={{
            background: '#fff',
            paddingInline: 24,
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'flex-end',
          }}
        >
          <Dropdown
            menu={{
              items: [
                {
                  key: 'logout',
                  icon: <LogoutOutlined />,
                  label: 'Sign out',
                  onClick: logout,
                },
              ],
            }}
          >
            <Space style={{ cursor: 'pointer' }}>
              <Avatar size="small" icon={<UserOutlined />} />
              <Typography.Text>{user?.name ?? user?.userCode ?? 'admin'}</Typography.Text>
            </Space>
          </Dropdown>
        </Header>
        <Content style={{ padding: 24 }}>
          <Outlet />
        </Content>
      </Layout>
    </Layout>
  );
}