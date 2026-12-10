import { ReloadOutlined, SaveOutlined } from '@ant-design/icons';
import {
  App as AntdApp,
  Button,
  Card,
  Drawer,
  Form,
  Input,
  Space,
  Table,
  Tag,
  Typography,
} from 'antd';
import { useCallback, useEffect, useState } from 'react';
import { api } from '../../api/client';
import type { ConfigEntry } from '../../api/types';

/** T1.10 全局配置页：单套配置的列表 + JSON 编辑。 */
export function ConfigPage() {
  const { message } = AntdApp.useApp();
  const [entries, setEntries] = useState<ConfigEntry[]>([]);
  const [loading, setLoading] = useState(false);
  const [editing, setEditing] = useState<ConfigEntry | null>(null);
  const [text, setText] = useState('');
  const [saving, setSaving] = useState(false);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      setEntries(await api<ConfigEntry[]>('/api/admin/v1/configs'));
    } catch (e) {
      message.error(e instanceof Error ? e.message : 'Failed to load configs');
    } finally {
      setLoading(false);
    }
  }, [message]);

  useEffect(() => {
    void load();
  }, [load]);

  const openEditor = (entry: ConfigEntry) => {
    setEditing(entry);
    setText(JSON.stringify(entry.value, null, 2));
  };

  const save = async () => {
    if (!editing) return;
    let value: unknown;
    try {
      value = JSON.parse(text);
    } catch {
      message.error('Invalid JSON');
      return;
    }
    setSaving(true);
    try {
      const updated = await api<ConfigEntry>(`/api/admin/v1/configs/${editing.key}`, {
        method: 'PUT',
        body: JSON.stringify({ value }),
      });
      message.success(`Updated ${updated.key} (v${updated.version})`);
      setEditing(null);
      await load();
    } catch (e) {
      message.error(e instanceof Error ? e.message : 'Save failed');
    } finally {
      setSaving(false);
    }
  };

  return (
    <>
      <div className="config-toolbar">
        <div>
          <Typography.Title level={4} style={{ margin: 0 }}>
            Global Config
          </Typography.Title>
          <Typography.Text type="secondary">
            Single-instance platform config (MVP). Cached 60s; updates invalidate immediately.
          </Typography.Text>
        </div>
        <Button icon={<ReloadOutlined />} onClick={() => void load()}>
          Refresh
        </Button>
      </div>
      <Card variant="borderless">
        <Table<ConfigEntry>
          rowKey="key"
          loading={loading}
          dataSource={entries}
          pagination={false}
          columns={[
            {
              title: 'Key',
              dataIndex: 'key',
              render: (key: string) => <span className="key-cell">{key}</span>,
            },
            {
              title: 'Value',
              dataIndex: 'value',
              render: (value: unknown) => (
                <Typography.Text code className="value-cell" title={JSON.stringify(value)}>
                  {JSON.stringify(value)}
                </Typography.Text>
              ),
            },
            {
              title: 'Version',
              dataIndex: 'version',
              width: 100,
              render: (v: number) => <Tag>v{v}</Tag>,
            },
            { title: 'Updated by', dataIndex: 'updatedBy', width: 130 },
            {
              title: 'Updated at',
              dataIndex: 'updatedAt',
              width: 190,
              render: (v?: string | null) => v ?? '—',
            },
            {
              title: '',
              width: 90,
              render: (_: unknown, entry: ConfigEntry) => (
                <Button type="link" onClick={() => openEditor(entry)}>
                  Edit
                </Button>
              ),
            },
          ]}
        />
      </Card>
      <Drawer
        title={editing ? `Edit ${editing.key}` : ''}
        width={520}
        open={!!editing}
        onClose={() => setEditing(null)}
        destroyOnClose
        extra={
          <Space>
            <Button onClick={() => setEditing(null)}>Cancel</Button>
            <Button type="primary" icon={<SaveOutlined />} loading={saving} onClick={() => void save()}>
              Save
            </Button>
          </Space>
        }
      >
        {editing && (
          <Form layout="vertical">
            <Form.Item label="Value (JSON)">
              <Input.TextArea
                className="config-json-editor"
                autoSize={{ minRows: 12, maxRows: 26 }}
                value={text}
                onChange={(e) => setText(e.target.value)}
              />
            </Form.Item>
          </Form>
        )}
      </Drawer>
    </>
  );
}