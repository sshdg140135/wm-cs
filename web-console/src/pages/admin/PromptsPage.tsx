import { PlusOutlined, SendOutlined } from '@ant-design/icons';
import {
  App as AntdApp,
  Button,
  Card,
  Col,
  Form,
  Input,
  Modal,
  Popconfirm,
  Row,
  Select,
  Space,
  Table,
  Tag,
  Typography,
} from 'antd';
import { useCallback, useEffect, useState } from 'react';
import { api } from '../../api/client';
import type { Prompt, PromptDraft } from '../../api/types';

const STATUS_COLOR: Record<string, string> = {
  published: 'green',
  draft: 'gold',
  archived: 'default',
};

const SCENES = [
  'system',
  'rag_answer',
  'tool_answer',
  'handoff_summary',
  'assist_draft',
  'translate',
];

/** T1.11 Prompt 页：按 code 过滤、版本化新建、发布。 */
export function PromptsPage() {
  const { message } = AntdApp.useApp();
  const [prompts, setPrompts] = useState<Prompt[]>([]);
  const [loading, setLoading] = useState(false);
  const [codeFilter, setCodeFilter] = useState<string>('');
  const [creating, setCreating] = useState(false);
  const [form] = Form.useForm();

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const q = codeFilter ? `?code=${encodeURIComponent(codeFilter)}` : '';
      setPrompts(await api<Prompt[]>(`/api/admin/v1/prompts${q}`));
    } catch (e) {
      message.error(e instanceof Error ? e.message : 'Failed to load prompts');
    } finally {
      setLoading(false);
    }
  }, [codeFilter, message]);

  useEffect(() => {
    void load();
  }, [load]);

  const openCreate = () => {
    form.resetFields();
    form.setFieldsValue({ scene: 'system', locale: '*' });
    setCreating(true);
  };

  const submitCreate = async () => {
    const values = (await form.validateFields()) as PromptDraft;
    try {
      const created = await api<Prompt>(`/api/admin/v1/prompts`, {
        method: 'POST',
        body: JSON.stringify(values),
      });
      message.success(`Created ${created.code}/${created.scene}/${created.locale} v${created.version}`);
      setCreating(false);
      await load();
    } catch (e) {
      message.error(e instanceof Error ? e.message : 'Create failed');
    }
  };

  const publish = async (p: Prompt) => {
    try {
      await api<Prompt>(`/api/admin/v1/prompts/${p.id}:publish`, { method: 'POST' });
      message.success(`Published ${p.code}/${p.scene}/${p.locale} v${p.version}`);
      await load();
    } catch (e) {
      message.error(e instanceof Error ? e.message : 'Publish failed');
    }
  };

  const codes = [...new Set(prompts.map((p) => p.code))];

  return (
    <>
      <div className="config-toolbar">
        <div>
          <Typography.Title level={4} style={{ margin: 0 }}>
            Prompt Templates
          </Typography.Title>
          <Typography.Text type="secondary">
            Versioned by code × scene × locale. One published version per combination.
          </Typography.Text>
        </div>
        <Space>
          <Select
            allowClear
            placeholder="Filter by code"
            style={{ width: 180 }}
            value={codeFilter || undefined}
            options={codes.map((c) => ({ value: c, label: c }))}
            onChange={(v) => setCodeFilter(v ?? '')}
          />
          <Button type="primary" icon={<PlusOutlined />} onClick={openCreate}>
            New prompt
          </Button>
        </Space>
      </div>
      <Card variant="borderless">
        <Table<Prompt>
          rowKey="id"
          loading={loading}
          dataSource={prompts}
          size="small"
          pagination={{ pageSize: 20 }}
          expandable={{
            expandedRowRender: (p) => (
              <Typography.Paragraph style={{ whiteSpace: 'pre-wrap', margin: 0 }}>
                {p.content}
              </Typography.Paragraph>
            ),
          }}
          columns={[
            { title: 'Code', dataIndex: 'code', width: 110 },
            { title: 'Scene', dataIndex: 'scene', width: 140 },
            { title: 'Locale', dataIndex: 'locale', width: 90 },
            {
              title: 'Version',
              dataIndex: 'version',
              width: 90,
              render: (v: number) => `v${v}`,
            },
            {
              title: 'Status',
              dataIndex: 'status',
              width: 110,
              render: (s: string) => <Tag color={STATUS_COLOR[s] ?? 'default'}>{s}</Tag>,
            },
            {
              title: 'Preview',
              dataIndex: 'content',
              ellipsis: true,
              render: (c: string) => c.slice(0, 80),
            },
            {
              title: '',
              width: 110,
              render: (_: unknown, row: Prompt) =>
                row.status !== 'published' && (
                  <Popconfirm
                    title={`Publish ${row.code}/${row.scene}/${row.locale} v${row.version}?`}
                    onConfirm={() => void publish(row)}
                  >
                    <Button type="link" size="small" icon={<SendOutlined />}>
                      Publish
                    </Button>
                  </Popconfirm>
                ),
            },
          ]}
        />
      </Card>
      <Modal
        title="New prompt version"
        open={creating}
        width={720}
        onCancel={() => setCreating(false)}
        onOk={() => void submitCreate()}
        okText="Create draft"
      >
        <Form form={form} layout="vertical">
          <Row gutter={12}>
            <Col span={8}>
              <Form.Item name="code" label="Code" rules={[{ required: true }]}>
                <Input placeholder="main" />
              </Form.Item>
            </Col>
            <Col span={8}>
              <Form.Item name="scene" label="Scene" rules={[{ required: true }]}>
                <Select options={SCENES.map((s) => ({ value: s, label: s }))} />
              </Form.Item>
            </Col>
            <Col span={8}>
              <Form.Item name="locale" label="Locale" rules={[{ required: true }]}>
                <Input placeholder="* / en_US / ar_SA" />
              </Form.Item>
            </Col>
          </Row>
          <Form.Item name="content" label="Content" rules={[{ required: true }]}>
            <Input.TextArea className="config-json-editor" autoSize={{ minRows: 8, maxRows: 18 }} />
          </Form.Item>
        </Form>
      </Modal>
    </>
  );
}