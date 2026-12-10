import { LockOutlined, UserOutlined } from '@ant-design/icons';
import { App as AntdApp, Button, Card, Form, Input, Typography } from 'antd';
import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { api, session } from '../../api/client';
import type { LoginResponse } from '../../api/types';

interface LoginForm {
  userCode: string;
  password: string;
}

/** T1.10 登录页：userCode + 密码 → JWT 存 localStorage → 跳转配置页。 */
export function LoginPage() {
  const navigate = useNavigate();
  const { message } = AntdApp.useApp();
  const [submitting, setSubmitting] = useState(false);

  const onFinish = async (values: LoginForm) => {
    setSubmitting(true);
    try {
      const data = await api<LoginResponse>('/api/admin/v1/auth/login', {
        method: 'POST',
        body: JSON.stringify(values),
        skipAuthRedirect: true,
      });
      session.save(data.token, data.user);
      navigate('/configs', { replace: true });
    } catch (e) {
      message.error(e instanceof Error ? e.message : 'Login failed');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="login-page">
      <Card className="login-card" variant="borderless">
        <div className="login-brand">
          <span className="login-brand-mark">WM</span>
          <div>
            <Typography.Title level={4} style={{ margin: 0 }}>
              WM-CS Admin
            </Typography.Title>
            <Typography.Text type="secondary">Cross-border logistics support console</Typography.Text>
          </div>
        </div>
        <Form<LoginForm> layout="vertical" onFinish={onFinish} requiredMark={false}>
          <Form.Item
            name="userCode"
            label="User code"
            rules={[{ required: true, message: 'Please enter your user code' }]}
          >
            <Input prefix={<UserOutlined />} autoComplete="username" autoFocus />
          </Form.Item>
          <Form.Item
            name="password"
            label="Password"
            rules={[{ required: true, message: 'Please enter your password' }]}
          >
            <Input.Password prefix={<LockOutlined />} autoComplete="current-password" />
          </Form.Item>
          <Button type="primary" htmlType="submit" block loading={submitting}>
            Sign in
          </Button>
        </Form>
        <div className="login-hint">Local dev seed account: admin / admin123</div>
      </Card>
    </div>
  );
}