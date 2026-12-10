import { DiffOutlined, PlusOutlined, RollbackOutlined, SendOutlined } from '@ant-design/icons';
import {
  App as AntdApp,
  Button,
  Drawer,
  Form,
  Input,
  Modal,
  Popconfirm,
  Row,
  Col,
  Select,
  Space,
  Table,
  Tag,
  Typography,
} from 'antd';
import { useCallback, useEffect, useMemo, useState } from 'react';
import { api } from '../../../api/client';
import type { BotVersion, BotVersionDraft, DiffEntry, VersionDiff } from '../../../api/types';

const STATUS_COLOR: Record<string, string> = {
  published: 'green',
  draft: 'gold',
  archived: 'default',
};

interface Props {
  botId: number;
  onChanged: () => Promise<void> | void;
}

/** 单个 Bot 的版本面板：新建草稿 / 发布 / 回滚 / 两版本 diff。 */
export function BotVersionsPanel({ botId, onChanged }: Props) {
  const { message } = AntdApp.useApp();
  const [versions, setVersions] = useState<BotVersion[]>([]);
  const [loading, setLoading] = useState(false);
  const [creating, setCreating] = useState(false);
  const [selected, setSelected] = useState<number[]>([]);
  const [diff, setDiff] = useState<VersionDiff | null>(null);
  const [diffLoading, setDiffLoading] = useState(false);
  const [form] = Form.useForm();

  const load = useCallback(async () => {
    setLoading(true);
    try {
      setVersions(await api<BotVersion[]>(`/api/admin/v1/bots/${botId}/versions`));
    } catch (e) {
      message.error(e instanceof Error ? e.message : 'Failed to load versions');
    } finally {
      setLoading(false);
    }
  }, [botId, message]);

  useEffect(() => {
    void load();
  }, [load]);

  const openCreate = () => {
    const latest = versions[0];
    form.setFieldsValue({
      flowRef: latest?.flowRef ?? 'flow_standard@1',
      promptSetRef: latest?.promptSetRef ?? 'main@1',
      handoffRuleSetRef: latest?.handoffRuleSetRef ?? 'default@1',
      modelPolicy: JSON.stringify(latest?.modelPolicy ?? { rag_answer: 'large', translate: 'small' }, null, 2),
      thresholds: JSON.stringify(
        latest?.thresholds ?? { faq_direct_answer: 0.86, rag_min_score: 0.55, groundedness_min: 0.7 },
        null,
        2,
      ),
      tools: JSON.stringify(
        latest?.tools ?? [
          { name: 'track_shipment', enabled: true, mode: 'mock' },
          { name: 'estimate_delivery', enabled: true, mode: 'mock' },
          { name: 'list_exceptions', enabled: true, mode: 'mock' },
        ],
        null,
        2,
      ),
    });
    setCreating(true);
  };

  const submitCreate = async () => {
    const values = await form.validateFields();
    let draft: BotVersionDraft;
    try {
      draft = {
        flowRef: values.flowRef,
        promptSetRef: values.promptSetRef,
        modelPolicy: JSON.parse(values.modelPolicy),
        thresholds: JSON.parse(values.thresholds),
        tools: JSON.parse(values.tools),
        handoffRuleSetRef: values.handoffRuleSetRef,
      };
    } catch {
      message.error('modelPolicy / thresholds / tools must be valid JSON');
      return;
    }
    try {
      const created = await api<BotVersion>(`/api/admin/v1/bots/${botId}/versions`, {
        method: 'POST',
        body: JSON.stringify(draft),
      });
      message.success(`Created v${created.version} (draft)`);
      setCreating(false);
      await load();
    } catch (e) {
      message.error(e instanceof Error ? e.message : 'Create failed');
    }
  };

  const publish = async (version: BotVersion) => {
    try {
      await api<BotVersion>(`/api/admin/v1/bots/${botId}/versions/${version.id}:publish`, {
        method: 'POST',
      });
      message.success(`Published v${version.version}`);
      await load();
      await onChanged();
    } catch (e) {
      message.error(e instanceof Error ? e.message : 'Publish failed');
    }
  };

  const rollback = async (version: BotVersion) => {
    try {
      await api<BotVersion>(`/api/admin/v1/bots/${botId}/versions/${version.id}:rollback`, {
        method: 'POST',
      });
      message.success(`Rolled back to v${version.version}`);
      await load();
      await onChanged();
    } catch (e) {
      message.error(e instanceof Error ? e.message : 'Rollback failed');
    }
  };

  const showDiff = async () => {
    if (selected.length !== 2) return;
    setDiffLoading(true);
    try {
      const [from, to] = selected;
      setDiff(
        await api<VersionDiff>(
          `/api/admin/v1/bots/${botId}/versions:diff?from=${from}&to=${to}`,
        ),
      );
    } catch (e) {
      message.error(e instanceof Error ? e.message : 'Diff failed');
    } finally {
      setDiffLoading(false);
    }
  };

  const diffRows = useMemo<DiffEntry[]>(() => diff?.fields ?? [], [diff]);

  return (
    <>
      <Space style={{ marginBottom: 12 }}>
        <Button type="primary" icon={<PlusOutlined />} onClick={openCreate}>
          New draft version
        </Button>
        <Button
          icon={<DiffOutlined />}
          disabled={selected.length !== 2}
          loading={diffLoading}
          onClick={() => void showDiff()}
        >
          Compare selected (2)
        </Button>
      </Space>
      <Table<BotVersion>
        rowKey="id"
        loading={loading}
        dataSource={versions}
        pagination={false}
        size="small"
        rowSelection={{
          selectedRowKeys: selected,
          onChange: (keys) => setSelected(keys as number[]),
          getCheckboxProps: () => ({}),
        }}
        columns={[
          {
            title: 'Version',
            dataIndex: 'version',
            width: 90,
            render: (v: number) => <b>v{v}</b>,
          },
          {
            title: 'Status',
            dataIndex: 'status',
            width: 110,
            render: (s: string) => <Tag color={STATUS_COLOR[s] ?? 'default'}>{s}</Tag>,
          },
          { title: 'flowRef', dataIndex: 'flowRef' },
          { title: 'promptSetRef', dataIndex: 'promptSetRef' },
          {
            title: 'Published at',
            dataIndex: 'publishedAt',
            width: 190,
            render: (v?: string | null) => v ?? '—',
          },
          { title: 'Created by', dataIndex: 'createdBy', width: 110 },
          {
            title: 'Actions',
            width: 220,
            render: (_: unknown, row: BotVersion) => (
              <Space>
                {row.status !== 'published' && (
                  <Popconfirm title={`Publish v${row.version}?`} onConfirm={() => void publish(row)}>
                    <Button type="link" size="small" icon={<SendOutlined />}>
                      Publish
                    </Button>
                  </Popconfirm>
                )}
                {row.status === 'archived' && (
                  <Popconfirm
                    title={`Roll back to v${row.version}?`}
                    onConfirm={() => void rollback(row)}
                  >
                    <Button type="link" size="small" icon={<RollbackOutlined />}>
                      Rollback
                    </Button>
                  </Popconfirm>
                )}
              </Space>
            ),
          },
        ]}
      />
      <Modal
        title="New draft version"
        open={creating}
        width={720}
        onCancel={() => setCreating(false)}
        onOk={() => void submitCreate()}
        okText="Create draft"
      >
        <Form form={form} layout="vertical">
          <Row gutter={12}>
            <Col span={8}>
              <Form.Item name="flowRef" label="flowRef" rules={[{ required: true }]}>
                <Input />
              </Form.Item>
            </Col>
            <Col span={8}>
              <Form.Item name="promptSetRef" label="promptSetRef" rules={[{ required: true }]}>
                <Input />
              </Form.Item>
            </Col>
            <Col span={8}>
              <Form.Item
                name="handoffRuleSetRef"
                label="handoffRuleSetRef"
                rules={[{ required: true }]}
              >
                <Input />
              </Form.Item>
            </Col>
          </Row>
          <Form.Item name="modelPolicy" label="modelPolicy (JSON)" rules={[{ required: true }]}>
            <Input.TextArea className="config-json-editor" autoSize={{ minRows: 4, maxRows: 8 }} />
          </Form.Item>
          <Form.Item name="thresholds" label="thresholds (JSON)" rules={[{ required: true }]}>
            <Input.TextArea className="config-json-editor" autoSize={{ minRows: 4, maxRows: 8 }} />
          </Form.Item>
          <Form.Item name="tools" label="tools (JSON array)" rules={[{ required: true }]}>
            <Input.TextArea className="config-json-editor" autoSize={{ minRows: 5, maxRows: 10 }} />
          </Form.Item>
        </Form>
      </Modal>
      <Drawer
        title={diff ? `Diff v${diff.from.version} → v${diff.to.version}` : ''}
        width={680}
        open={!!diff}
        onClose={() => setDiff(null)}
      >
        <Table<DiffEntry>
          rowKey="field"
          dataSource={diffRows}
          pagination={false}
          size="small"
          rowClassName={(r) => (r.changed ? '' : 'diff-unchanged')}
          columns={[
            {
              title: 'Field',
              dataIndex: 'field',
              width: 150,
              render: (f: string, r: DiffEntry) => (
                <Space>
                  {r.changed ? <Tag color="orange">changed</Tag> : <Tag>same</Tag>}
                  <b>{f}</b>
                </Space>
              ),
            },
            {
              title: 'From',
              dataIndex: 'from',
              render: (v: unknown) => (
                <Typography.Text code style={{ whiteSpace: 'pre-wrap' }}>
                  {JSON.stringify(v)}
                </Typography.Text>
              ),
            },
            {
              title: 'To',
              dataIndex: 'to',
              render: (v: unknown) => (
                <Typography.Text code style={{ whiteSpace: 'pre-wrap' }}>
                  {JSON.stringify(v)}
                </Typography.Text>
              ),
            },
          ]}
        />
      </Drawer>
    </>
  );
}

export { Select };