import { DeleteOutlined, PlusOutlined, SendOutlined } from '@ant-design/icons';
import {
  App as AntdApp,
  Button,
  Card,
  Form,
  Input,
  InputNumber,
  List,
  Modal,
  Popconfirm,
  Select,
  Space,
  Table,
  Tag,
  Typography,
} from 'antd';
import { useCallback, useEffect, useState } from 'react';
import { api } from '../../api/client';
import type { FaqDraft, FaqEntry } from '../../api/types';

const LOCALES = ['en_US', 'ar_SA'];
const STATUS_COLOR: Record<string, string> = {
  published: 'green',
  draft: 'gold',
  archived: 'default',
};

interface VariantRow {
  locale: string;
  question: string;
}

interface AnswerRow {
  locale: string;
  answerMd: string;
}

/** T1.12 FAQ 页：多语言问法/答案整体编辑 + 发布。 */
export function FaqPage() {
  const { message } = AntdApp.useApp();
  const [faqs, setFaqs] = useState<FaqEntry[]>([]);
  const [loading, setLoading] = useState(false);
  const [editing, setEditing] = useState<FaqEntry | null>(null);
  const [creating, setCreating] = useState(false);
  const [variants, setVariants] = useState<VariantRow[]>([]);
  const [answers, setAnswers] = useState<AnswerRow[]>([]);
  const [form] = Form.useForm();

  const load = useCallback(async () => {
    setLoading(true);
    try {
      setFaqs(await api<FaqEntry[]>('/api/admin/v1/kb/faq'));
    } catch (e) {
      message.error(e instanceof Error ? e.message : 'Failed to load FAQ');
    } finally {
      setLoading(false);
    }
  }, [message]);

  useEffect(() => {
    void load();
  }, [load]);

  const openCreate = () => {
    form.resetFields();
    form.setFieldsValue({ priority: 0 });
    setVariants([{ locale: 'en_US', question: '' }]);
    setAnswers([{ locale: 'en_US', answerMd: '' }]);
    setCreating(true);
  };

  const openEdit = (faq: FaqEntry) => {
    form.setFieldsValue({
      category: faq.category,
      priority: faq.priority,
      effectiveFrom: faq.effectiveFrom,
      effectiveTo: faq.effectiveTo,
    });
    setVariants(faq.variants.map((v) => ({ locale: v.locale, question: v.question })));
    setAnswers(faq.answers.map((a) => ({ locale: a.locale, answerMd: a.answerMd })));
    setEditing(faq);
  };

  const closeEditor = () => {
    setEditing(null);
    setCreating(false);
  };

  const submit = async () => {
    const meta = await form.validateFields();
    const payload: FaqDraft = {
      category: meta.category,
      priority: meta.priority,
      effectiveFrom: meta.effectiveFrom || null,
      effectiveTo: meta.effectiveTo || null,
      variants: variants.filter((v) => v.question.trim()),
      answers: answers.filter((a) => a.answerMd.trim()),
    };
    if (!payload.variants.length || !payload.answers.length) {
      message.error('At least one variant and one answer are required');
      return;
    }
    try {
      if (editing) {
        await api<FaqEntry>(`/api/admin/v1/kb/faq/${editing.id}`, {
          method: 'PUT',
          body: JSON.stringify(payload),
        });
        message.success(`Updated FAQ #${editing.id}`);
      } else {
        const created = await api<FaqEntry>('/api/admin/v1/kb/faq', {
          method: 'POST',
          body: JSON.stringify(payload),
        });
        message.success(`Created FAQ #${created.id}`);
      }
      closeEditor();
      await load();
    } catch (e) {
      message.error(e instanceof Error ? e.message : 'Save failed');
    }
  };

  const publish = async (faq: FaqEntry) => {
    try {
      await api<FaqEntry>(`/api/admin/v1/kb/faq/${faq.id}:publish`, {
        method: 'POST',
        body: '{}',
      });
      message.success(`Published FAQ #${faq.id}`);
      await load();
    } catch (e) {
      message.error(e instanceof Error ? e.message : 'Publish failed');
    }
  };

  const editorOpen = creating || !!editing;

  return (
    <>
      <div className="config-toolbar">
        <div>
          <Typography.Title level={4} style={{ margin: 0 }}>
            FAQ
          </Typography.Title>
          <Typography.Text type="secondary">
            Multi-locale question variants and answers. Publishing re-indexes the FAQ.
          </Typography.Text>
        </div>
        <Button type="primary" icon={<PlusOutlined />} onClick={openCreate}>
          New FAQ
        </Button>
      </div>
      <Card variant="borderless">
        <Table<FaqEntry>
          rowKey="id"
          loading={loading}
          dataSource={faqs}
          size="small"
          pagination={{ pageSize: 20 }}
          expandable={{
            expandedRowRender: (faq) => (
              <Space direction="vertical" style={{ width: '100%' }}>
                <div>
                  <Typography.Text strong>Variants:</Typography.Text>
                  <List
                    size="small"
                    dataSource={faq.variants}
                    renderItem={(v) => (
                      <List.Item>
                        <Tag>{v.locale}</Tag> {v.question}
                      </List.Item>
                    )}
                  />
                </div>
                <div>
                  <Typography.Text strong>Answers:</Typography.Text>
                  <List
                    size="small"
                    dataSource={faq.answers}
                    renderItem={(a) => (
                      <List.Item>
                        <Tag>{a.locale}</Tag>
                        <span style={{ whiteSpace: 'pre-wrap' }}>{a.answerMd}</span>
                      </List.Item>
                    )}
                  />
                </div>
              </Space>
            ),
          }}
          columns={[
            { title: 'ID', dataIndex: 'id', width: 70 },
            { title: 'Category', dataIndex: 'category', width: 130 },
            { title: 'Priority', dataIndex: 'priority', width: 90 },
            {
              title: 'Variants',
              dataIndex: 'variants',
              width: 100,
              render: (vs) => `${vs.length}`,
            },
            {
              title: 'Locales',
              dataIndex: 'answers',
              width: 160,
              render: (as: Array<{ locale: string }>) => (
                <Space size={4}>
                  {[...new Set(as.map((a) => a.locale))].map((l) => (
                    <Tag key={l}>{l}</Tag>
                  ))}
                </Space>
              ),
            },
            {
              title: 'Status',
              dataIndex: 'status',
              width: 110,
              render: (s: string) => <Tag color={STATUS_COLOR[s] ?? 'default'}>{s}</Tag>,
            },
            {
              title: '',
              width: 200,
              render: (_: unknown, row: FaqEntry) => (
                <Space>
                  <Button type="link" size="small" onClick={() => openEdit(row)}>
                    Edit
                  </Button>
                  {row.status !== 'published' && (
                    <Popconfirm
                      title={`Publish FAQ #${row.id}?`}
                      onConfirm={() => void publish(row)}
                    >
                      <Button type="link" size="small" icon={<SendOutlined />}>
                        Publish
                      </Button>
                    </Popconfirm>
                  )}
                </Space>
              ),
            },
          ]}
        />
      </Card>

      <Modal
        title={editing ? `Edit FAQ #${editing.id}` : 'New FAQ'}
        open={editorOpen}
        width={900}
        onCancel={closeEditor}
        onOk={() => void submit()}
        okText={editing ? 'Save' : 'Create draft'}
      >
        <Form form={form} layout="vertical">
          <Space size={12} style={{ display: 'flex' }}>
            <Form.Item name="category" label="Category" style={{ width: 160 }}>
              <Select
                allowClear
                options={['tracking', 'delivery', 'customs', 'restrictions'].map((c) => ({
                  value: c,
                  label: c,
                }))}
              />
            </Form.Item>
            <Form.Item name="priority" label="Priority" style={{ width: 120 }}>
              <InputNumber min={-100} max={100} />
            </Form.Item>
          </Space>

          <Typography.Text strong style={{ display: 'block', marginBottom: 8 }}>
            Question variants
          </Typography.Text>
          {variants.map((v, i) => (
            <Space key={i} align="start" style={{ display: 'flex', marginBottom: 8 }}>
              <Select
                value={v.locale}
                style={{ width: 110 }}
                options={LOCALES.map((l) => ({ value: l, label: l }))}
                onChange={(locale) =>
                  setVariants((prev) => prev.map((x, idx) => (idx === i ? { ...x, locale } : x)))
                }
              />
              <Input
                value={v.question}
                placeholder="How can I track my parcel?"
                onChange={(e) =>
                  setVariants((prev) =>
                    prev.map((x, idx) => (idx === i ? { ...x, question: e.target.value } : x)),
                  )
                }
              />
              <Button
                icon={<DeleteOutlined />}
                danger
                onClick={() => setVariants((prev) => prev.filter((_, idx) => idx !== i))}
              />
            </Space>
          ))}
          <Button
            type="dashed"
            icon={<PlusOutlined />}
            style={{ marginBottom: 16 }}
            onClick={() => setVariants((prev) => [...prev, { locale: 'en_US', question: '' }])}
          >
            Add variant
          </Button>

          <Typography.Text strong style={{ display: 'block', marginBottom: 8 }}>
            Answers (one per locale)
          </Typography.Text>
          {answers.map((a, i) => (
            <Space key={i} align="start" style={{ display: 'flex', marginBottom: 8 }}>
              <Select
                value={a.locale}
                style={{ width: 110 }}
                options={LOCALES.map((l) => ({ value: l, label: l }))}
                onChange={(locale) =>
                  setAnswers((prev) => prev.map((x, idx) => (idx === i ? { ...x, locale } : x)))
                }
              />
              <Input.TextArea
                value={a.answerMd}
                autoSize={{ minRows: 2, maxRows: 6 }}
                onChange={(e) =>
                  setAnswers((prev) =>
                    prev.map((x, idx) => (idx === i ? { ...x, answerMd: e.target.value } : x)),
                  )
                }
              />
              <Button
                icon={<DeleteOutlined />}
                danger
                onClick={() => setAnswers((prev) => prev.filter((_, idx) => idx !== i))}
              />
            </Space>
          ))}
          <Button
            type="dashed"
            icon={<PlusOutlined />}
            onClick={() => setAnswers((prev) => [...prev, { locale: 'en_US', answerMd: '' }])}
          >
            Add answer
          </Button>
        </Form>
      </Modal>
    </>
  );
}