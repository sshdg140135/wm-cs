import { BugOutlined, PlusOutlined, SaveOutlined } from '@ant-design/icons';
import {
  App as AntdApp,
  Button,
  Card,
  Drawer,
  Form,
  Input,
  Modal,
  Segmented,
  Space,
  Table,
  Tag,
  Typography,
} from 'antd';
import { useCallback, useEffect, useState } from 'react';
import { api } from '../../api/client';
import type { Tool, ToolDraft, ToolFault } from '../../api/types';

const FAULT_OPTIONS: { label: string; value: ToolFault }[] = [
  { label: 'Normal', value: 'none' },
  { label: 'Timeout', value: 'timeout' },
  { label: 'Error', value: 'error' },
  { label: 'Empty', value: 'empty' },
];

const FAULT_COLOR: Record<ToolFault, string> = {
  none: 'green',
  timeout: 'orange',
  error: 'red',
  empty: 'gold',
};

/** T1.11 工具页：契约查看、模式切换、Mock 故障开关。 */
export function ToolsPage() {
  const { message } = AntdApp.useApp();
  const [tools, setTools] = useState<Tool[]>([]);
  const [loading, setLoading] = useState(false);
  const [editing, setEditing] = useState<Tool | null>(null);
  const [contractText, setContractText] = useState('');
  const [saving, setSaving] = useState(false);
  const [creating, setCreating] = useState(false);
  const [createForm] = Form.useForm();

  const load = useCallback(async () => {
    setLoading(true);
    try {
      setTools(await api<Tool[]>('/api/admin/v1/tools'));
    } catch (e) {
      message.error(e instanceof Error ? e.message : 'Failed to load tools');
    } finally {
      setLoading(false);
    }
  }, [message]);

  useEffect(() => {
    void load();
  }, [load]);

  const setFault = async (tool: Tool, fault: ToolFault) => {
    try {
      const updated = await api<Tool>(`/api/admin/v1/tools/${tool.code}/fault`, {
        method: 'PUT',
        body: JSON.stringify({ mockFault: fault }),
      });
      message.success(`${updated.code}: fault = ${updated.mockFault}`);
      await load();
    } catch (e) {
      message.error(e instanceof Error ? e.message : 'Fault switch failed');
    }
  };

  const openEditor = (tool: Tool) => {
    setEditing(tool);
    setContractText(JSON.stringify(tool.contract, null, 2));
  };

  const saveContract = async () => {
    if (!editing) return;
    let contract: unknown;
    try {
      contract = JSON.parse(contractText);
    } catch {
      message.error('Contract must be valid JSON');
      return;
    }
    setSaving(true);
    try {
      await api<Tool>(`/api/admin/v1/tools/${editing.code}`, {
        method: 'PUT',
        body: JSON.stringify({ contract }),
      });
      message.success(`Updated ${editing.code}`);
      setEditing(null);
      await load();
    } catch (e) {
      message.error(e instanceof Error ? e.message : 'Save failed');
    } finally {
      setSaving(false);
    }
  };

  const submitCreate = async () => {
    const values = await createForm.validateFields();
    let draft: ToolDraft;
    try {
      draft = {
        code: values.code,
        contract: JSON.parse(values.contract),
        mode: values.mode ?? 'mock',
      };
    } catch {
      message.error('Contract must be valid JSON');
      return;
    }
    try {
      const created = await api<Tool>(`/api/admin/v1/tools`, {
        method: 'POST',
        body: JSON.stringify(draft),
      });
      message.success(`Created tool ${created.code}`);
      setCreating(false);
      await load();
    } catch (e) {
      message.error(e instanceof Error ? e.message : 'Create failed');
    }
  };

  return (
    <>
      <div className="config-toolbar">
        <div>
          <Typography.Title level={4} style={{ margin: 0 }}>
            Tools
          </Typography.Title>
          <Typography.Text type="secondary">
            Mock tools with injectable faults (timeout / error / empty) for drills and evaluation.
          </Typography.Text>
        </div>
        <Button
          type="primary"
          icon={<PlusOutlined />}
          onClick={() => {
            createForm.resetFields();
            createForm.setFieldsValue({
              mode: 'mock',
              contract: JSON.stringify(
                { input: { type: 'object', properties: {} }, output: { type: 'object' } },
                null,
                2,
              ),
            });
            setCreating(true);
          }}
        >
          New tool
        </Button>
      </div>
      <Card variant="borderless">
        <Table<Tool>
          rowKey="id"
          loading={loading}
          dataSource={tools}
          pagination={false}
          size="small"
          columns={[
            { title: 'Code', dataIndex: 'code', width: 180 },
            {
              title: 'Mode',
              dataIndex: 'mode',
              width: 90,
              render: (m: string) => <Tag>{m}</Tag>,
            },
            {
              title: 'Mock fault',
              dataIndex: 'mockFault',
              width: 300,
              render: (f: ToolFault, row: Tool) => (
                <Segmented<ToolFault>
                  size="small"
                  value={f}
                  options={FAULT_OPTIONS.map((o) => ({
                    ...o,
                    label: (
                      <span style={{ color: o.value === f ? '#fff' : undefined }}>{o.label}</span>
                    ),
                  }))}
                  onChange={(v) => void setFault(row, v)}
                />
              ),
            },
            {
              title: 'Fault state',
              dataIndex: 'mockFault',
              width: 110,
              render: (f: ToolFault) => <Tag color={FAULT_COLOR[f]}>{f}</Tag>,
            },
            { title: 'Updated at', dataIndex: 'updatedAt', width: 190, render: (v?) => v ?? '—' },
            {
              title: '',
              width: 150,
              render: (_: unknown, row: Tool) => (
                <Space>
                  <Button type="link" size="small" onClick={() => openEditor(row)}>
                    Contract
                  </Button>
                  <Button
                    type="link"
                    size="small"
                    icon={<BugOutlined />}
                    onClick={() => void setFault(row, row.mockFault === 'none' ? 'timeout' : 'none')}
                  >
                    Toggle
                  </Button>
                </Space>
              ),
            },
          ]}
        />
      </Card>
      <Drawer
        title={editing ? `Contract · ${editing.code}` : ''}
        width={560}
        open={!!editing}
        onClose={() => setEditing(null)}
        destroyOnClose
        extra={
          <Space>
            <Button onClick={() => setEditing(null)}>Cancel</Button>
            <Button
              type="primary"
              icon={<SaveOutlined />}
              loading={saving}
              onClick={() => void saveContract()}
            >
              Save
            </Button>
          </Space>
        }
      >
        <Form layout="vertical">
          <Form.Item label="Contract (JSON Schema)">
            <Input.TextArea
              className="config-json-editor"
              autoSize={{ minRows: 14, maxRows: 28 }}
              value={contractText}
              onChange={(e) => setContractText(e.target.value)}
            />
          </Form.Item>
        </Form>
      </Drawer>
      <Modal
        title="New tool"
        open={creating}
        width={640}
        onCancel={() => setCreating(false)}
        onOk={() => void submitCreate()}
        okText="Create"
      >
        <Form form={createForm} layout="vertical">
          <Form.Item name="code" label="Code" rules={[{ required: true }]}>
            <Input placeholder="track_shipment" />
          </Form.Item>
          <Form.Item name="mode" label="Mode">
            <Segmented options={['mock', 'real']} />
          </Form.Item>
          <Form.Item name="contract" label="Contract (JSON Schema)" rules={[{ required: true }]}>
            <Input.TextArea className="config-json-editor" autoSize={{ minRows: 8, maxRows: 16 }} />
          </Form.Item>
        </Form>
      </Modal>
    </>
  );
}