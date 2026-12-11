import {
  HistoryOutlined,
  PlusOutlined,
  SendOutlined,
  UploadOutlined,
} from '@ant-design/icons';
import {
  App as AntdApp,
  Button,
  Card,
  Drawer,
  Form,
  Input,
  Modal,
  Popconfirm,
  Select,
  Space,
  Table,
  Tabs,
  Tag,
  Typography,
  Upload,
} from 'antd';
import { useCallback, useEffect, useMemo, useState } from 'react';
import { api } from '../../api/client';
import type {
  KbArticle,
  KbArticleDraft,
  KbArticleVersion,
  ReviewState,
} from '../../api/types';

const LOCALES = ['en_US', 'ar_SA'];
const CATEGORIES = ['customs', 'delivery', 'tracking', 'restrictions', 'general'];

const STATUS_COLOR: Record<string, string> = {
  published: 'green',
  draft: 'gold',
  archived: 'default',
};

const REVIEW_COLOR: Record<ReviewState, string> = {
  draft: 'gold',
  reviewed: 'green',
  stale: 'orange',
};

/** T1.12 文章页：编辑 / 导入 / 多语言版本 / 发布 / 回滚。 */
export function ArticlesPage() {
  const { message } = AntdApp.useApp();
  const [articles, setArticles] = useState<KbArticle[]>([]);
  const [loading, setLoading] = useState(false);
  const [statusFilter, setStatusFilter] = useState<string>('');
  const [creating, setCreating] = useState(false);
  const [detail, setDetail] = useState<KbArticle | null>(null);
  const [editingVersion, setEditingVersion] = useState<KbArticleVersion | null>(null);
  const [versionContent, setVersionContent] = useState('');
  const [addingVersion, setAddingVersion] = useState(false);
  const [form] = Form.useForm();
  const [versionForm] = Form.useForm();

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const q = statusFilter ? `?status=${encodeURIComponent(statusFilter)}` : '';
      setArticles(await api<KbArticle[]>(`/api/admin/v1/kb/articles${q}`));
    } catch (e) {
      message.error(e instanceof Error ? e.message : 'Failed to load articles');
    } finally {
      setLoading(false);
    }
  }, [statusFilter, message]);

  useEffect(() => {
    void load();
  }, [load]);

  const openDetail = async (a: KbArticle) => {
    try {
      setDetail(await api<KbArticle>(`/api/admin/v1/kb/articles/${a.id}`));
    } catch (e) {
      message.error(e instanceof Error ? e.message : 'Failed to load article');
    }
  };

  const refreshDetail = async (id: number) => {
    try {
      const fresh = await api<KbArticle>(`/api/admin/v1/kb/articles/${id}`);
      setDetail(fresh);
    } catch {
      setDetail(null);
    }
    await load();
  };

  const submitCreate = async () => {
    const values = (await form.validateFields()) as KbArticleDraft;
    try {
      const created = await api<KbArticle>('/api/admin/v1/kb/articles', {
        method: 'POST',
        body: JSON.stringify({ ...values, tags: values.tags ?? [] }),
      });
      message.success(`Created article #${created.id} (${created.versions[0]?.locale})`);
      setCreating(false);
      await load();
      await openDetail(created);
    } catch (e) {
      message.error(e instanceof Error ? e.message : 'Create failed');
    }
  };

  const submitAddVersion = async () => {
    if (!detail) return;
    const values = await versionForm.validateFields();
    try {
      const v = await api<KbArticleVersion>(`/api/admin/v1/kb/articles/${detail.id}/versions`, {
        method: 'POST',
        body: JSON.stringify(values),
      });
      message.success(`Added ${v.locale} v${v.version}`);
      setAddingVersion(false);
      await refreshDetail(detail.id);
    } catch (e) {
      message.error(e instanceof Error ? e.message : 'Add version failed');
    }
  };

  const publish = async (v: KbArticleVersion) => {
    if (!detail) return;
    try {
      await api<KbArticle>(`/api/admin/v1/kb/articles/${detail.id}/versions/${v.id}:publish`, {
        method: 'POST',
        body: '{}',
      });
      message.success(`Published ${v.locale} v${v.version}`);
      await refreshDetail(detail.id);
    } catch (e) {
      message.error(e instanceof Error ? e.message : 'Publish failed');
    }
  };

  const rollback = async (v: KbArticleVersion) => {
    if (!detail) return;
    try {
      await api<KbArticle>(`/api/admin/v1/kb/articles/${detail.id}/versions/${v.id}:rollback`, {
        method: 'POST',
        body: '{}',
      });
      message.success(`Rolled back to ${v.locale} v${v.version}`);
      await refreshDetail(detail.id);
    } catch (e) {
      message.error(e instanceof Error ? e.message : 'Rollback failed');
    }
  };

  const importFile = async (file: File) => {
    const text = await file.text();
    form.setFieldsValue({
      locale: form.getFieldValue('locale') || 'en_US',
      title: form.getFieldValue('title') || file.name.replace(/\.[^.]+$/, ''),
      contentMd: text,
    });
    message.success(`Imported ${file.name} into the editor`);
    return false;
  };

  const openVersionEditor = (v: KbArticleVersion) => {
    setEditingVersion(v);
    setVersionContent(v.contentMd);
  };

  const localeLabel = useMemo(
    () => (locale: string) => <Tag>{locale === 'ar_SA' ? 'ar_SA (RTL)' : locale}</Tag>,
    [],
  );

  return (
    <>
      <div className="config-toolbar">
        <div>
          <Typography.Title level={4} style={{ margin: 0 }}>
            Knowledge Articles
          </Typography.Title>
          <Typography.Text type="secondary">
            Markdown articles with per-locale versions. Publish triggers indexing (outbox →
            RocketMQ → ingest).
          </Typography.Text>
        </div>
        <Space>
          <Select
            allowClear
            placeholder="Status"
            style={{ width: 140 }}
            value={statusFilter || undefined}
            options={['draft', 'published', 'archived'].map((s) => ({ value: s, label: s }))}
            onChange={(v) => setStatusFilter(v ?? '')}
          />
          <Button
            type="primary"
            icon={<PlusOutlined />}
            onClick={() => {
              form.resetFields();
              form.setFieldsValue({ locale: 'en_US', tags: [] });
              setCreating(true);
            }}
          >
            New article
          </Button>
        </Space>
      </div>
      <Card variant="borderless">
        <Table<KbArticle>
          rowKey="id"
          loading={loading}
          dataSource={articles}
          size="small"
          pagination={{ pageSize: 20 }}
          onRow={(row) => ({ onClick: () => void openDetail(row), style: { cursor: 'pointer' } })}
          columns={[
            { title: 'ID', dataIndex: 'id', width: 70 },
            {
              title: 'Title',
              dataIndex: 'title',
              render: (t: string | null) =>
                t ?? <Typography.Text type="secondary">（untitled draft）</Typography.Text>,
            },
            {
              title: 'Locale',
              dataIndex: 'locale',
              width: 110,
              render: (l: string | null) => (l ? localeLabel(l) : '—'),
            },
            { title: 'Category', dataIndex: 'category', width: 110 },
            {
              title: 'Tags',
              dataIndex: 'tags',
              width: 200,
              render: (tags: string[]) => (
                <Space size={4} wrap>
                  {tags.map((t) => (
                    <Tag key={t}>{t}</Tag>
                  ))}
                </Space>
              ),
            },
            {
              title: 'Current',
              dataIndex: 'currentVersion',
              width: 90,
              render: (v: number | null | undefined) => (v ? `v${v}` : '—'),
            },
            {
              title: 'Status',
              dataIndex: 'status',
              width: 110,
              render: (s: string) => <Tag color={STATUS_COLOR[s] ?? 'default'}>{s}</Tag>,
            },
            { title: 'Updated', dataIndex: 'updatedAt', width: 180, render: (v?) => v ?? '—' },
          ]}
        />
      </Card>

      {/* 新建文章 */}
      <Modal
        title="New article"
        open={creating}
        width={860}
        onCancel={() => setCreating(false)}
        onOk={() => void submitCreate()}
        okText="Create draft"
      >
        <Form form={form} layout="vertical">
          <Space align="start" style={{ display: 'flex' }} size={12}>
            <Form.Item name="locale" label="Locale" rules={[{ required: true }]} style={{ width: 140 }}>
              <Select options={LOCALES.map((l) => ({ value: l, label: l }))} />
            </Form.Item>
            <Form.Item name="category" label="Category" style={{ width: 160 }}>
              <Select
                allowClear
                options={CATEGORIES.map((c) => ({ value: c, label: c }))}
              />
            </Form.Item>
            <Form.Item name="tags" label="Tags" style={{ width: 220 }}>
              <Select mode="tags" placeholder="add tags" />
            </Form.Item>
            <Form.Item label="Import file">
              <Upload beforeUpload={(f) => void importFile(f as File)} showUploadList={false}
                accept=".md,.markdown,.txt,.html,.htm">
                <Button icon={<UploadOutlined />}>Import</Button>
              </Upload>
            </Form.Item>
          </Space>
          <Form.Item name="title" label="Title" rules={[{ required: true }]}>
            <Input placeholder="Customs Clearance Guide" />
          </Form.Item>
          <Form.Item name="contentMd" label="Content (Markdown)" rules={[{ required: true }]}>
            <Input.TextArea className="config-json-editor" autoSize={{ minRows: 12, maxRows: 24 }} />
          </Form.Item>
        </Form>
      </Modal>

      {/* 文章详情抽屉 */}
      <Drawer
        title={detail ? `Article #${detail.id} · ${detail.title ?? 'untitled'}` : ''}
        width={960}
        open={!!detail}
        onClose={() => setDetail(null)}
        extra={
          detail && (
            <Button icon={<PlusOutlined />} onClick={() => {
              versionForm.resetFields();
              versionForm.setFieldsValue({ locale: 'en_US' });
              setAddingVersion(true);
            }}>
              Add version
            </Button>
          )
        }
      >
        {detail && (
          <Tabs
            items={[
              {
                key: 'versions',
                label: `Versions (${detail.versions.length})`,
                children: (
                  <Table<KbArticleVersion>
                    rowKey="id"
                    dataSource={detail.versions}
                    size="small"
                    pagination={false}
                    columns={[
                      { title: 'Locale', dataIndex: 'locale', width: 100, render: localeLabel },
                      { title: 'Version', dataIndex: 'version', width: 90, render: (v: number) => `v${v}` },
                      { title: 'Title', dataIndex: 'title' },
                      {
                        title: 'Review',
                        dataIndex: 'reviewState',
                        width: 110,
                        render: (s: ReviewState) => <Tag color={REVIEW_COLOR[s]}>{s}</Tag>,
                      },
                      {
                        title: 'Current',
                        width: 100,
                        render: (_: unknown, v: KbArticleVersion) =>
                          v.id === detail.currentVersionId ? <Tag color="blue">current</Tag> : null,
                      },
                      { title: 'Published at', dataIndex: 'publishedAt', width: 180, render: (v?) => v ?? '—' },
                      {
                        title: '',
                        width: 220,
                        render: (_: unknown, v: KbArticleVersion) => (
                          <Space>
                            <Button type="link" size="small" onClick={() => openVersionEditor(v)}>
                              View
                            </Button>
                            {v.reviewState !== 'reviewed' && (
                              <Popconfirm
                                title={`Publish ${v.locale} v${v.version}?`}
                                onConfirm={() => void publish(v)}
                              >
                                <Button type="link" size="small" icon={<SendOutlined />}>
                                  Publish
                                </Button>
                              </Popconfirm>
                            )}
                            {v.reviewState === 'stale' && (
                              <Popconfirm
                                title={`Roll back to ${v.locale} v${v.version}?`}
                                onConfirm={() => void rollback(v)}
                              >
                                <Button type="link" size="small" icon={<HistoryOutlined />}>
                                  Rollback
                                </Button>
                              </Popconfirm>
                            )}
                          </Space>
                        ),
                      },
                    ]}
                  />
                ),
              },
              {
                key: 'meta',
                label: 'Meta',
                children: (
                  <Space direction="vertical">
                    <Typography.Text>Category: {detail.category ?? '—'}</Typography.Text>
                    <Typography.Text>
                      Tags: {detail.tags.length ? detail.tags.join(', ') : '—'}
                    </Typography.Text>
                    <Typography.Text>Status: {detail.status}</Typography.Text>
                    <Typography.Text>Created by: {detail.createdBy ?? '—'}</Typography.Text>
                  </Space>
                ),
              },
            ]}
          />
        )}
      </Drawer>

      <Modal
        title="Add version"
        open={addingVersion}
        width={860}
        onCancel={() => setAddingVersion(false)}
        onOk={() => void submitAddVersion()}
        okText="Add draft"
      >
        <Form form={versionForm} layout="vertical">
          <Form.Item name="locale" label="Locale" rules={[{ required: true }]} style={{ width: 160 }}>
            <Select options={LOCALES.map((l) => ({ value: l, label: l }))} />
          </Form.Item>
          <Form.Item name="title" label="Title" rules={[{ required: true }]}>
            <Input />
          </Form.Item>
          <Form.Item name="contentMd" label="Content (Markdown)" rules={[{ required: true }]}>
            <Input.TextArea className="config-json-editor" autoSize={{ minRows: 12, maxRows: 24 }} />
          </Form.Item>
        </Form>
      </Modal>

      <Drawer
        title={editingVersion ? `${editingVersion.locale} v${editingVersion.version}` : ''}
        width={760}
        open={!!editingVersion}
        onClose={() => setEditingVersion(null)}
      >
        <Typography.Title level={5}>{editingVersion?.title}</Typography.Title>
        <Input.TextArea
          readOnly
          className="config-json-editor"
          autoSize={{ minRows: 18, maxRows: 30 }}
          value={versionContent}
        />
      </Drawer>
    </>
  );
}