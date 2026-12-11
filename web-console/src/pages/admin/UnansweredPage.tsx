import { CheckOutlined } from '@ant-design/icons';
import {
  App as AntdApp,
  Button,
  Card,
  Segmented,
  Table,
  Tag,
  Typography,
} from 'antd';
import { useCallback, useEffect, useState } from 'react';
import { api } from '../../api/client';
import type { UnansweredQuestion } from '../../api/types';

/** T1.12 未命中问题页：知识缺口看板（design.md §7.3 运营反馈闭环）。 */
export function UnansweredPage() {
  const { message } = AntdApp.useApp();
  const [questions, setQuestions] = useState<UnansweredQuestion[]>([]);
  const [loading, setLoading] = useState(false);
  const [filter, setFilter] = useState<'open' | 'resolved' | 'all'>('open');

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const q =
        filter === 'all' ? '' : `?resolved=${filter === 'resolved' ? 'true' : 'false'}`;
      setQuestions(await api<UnansweredQuestion[]>(`/api/admin/v1/kb/unanswered${q}`));
    } catch (e) {
      message.error(e instanceof Error ? e.message : 'Failed to load unanswered questions');
    } finally {
      setLoading(false);
    }
  }, [filter, message]);

  useEffect(() => {
    void load();
  }, [load]);

  const resolve = async (q: UnansweredQuestion) => {
    try {
      await api<UnansweredQuestion>(`/api/admin/v1/kb/unanswered/${q.id}:resolve`, {
        method: 'POST',
        body: '{}',
      });
      message.success(`Marked #${q.id} resolved`);
      await load();
    } catch (e) {
      message.error(e instanceof Error ? e.message : 'Resolve failed');
    }
  };

  return (
    <>
      <div className="config-toolbar">
        <div>
          <Typography.Title level={4} style={{ margin: 0 }}>
            Unanswered Questions
          </Typography.Title>
          <Typography.Text type="secondary">
            Knowledge gaps from bot conversations. Mark resolved once the article/FAQ is added.
          </Typography.Text>
        </div>
        <Segmented<'open' | 'resolved' | 'all'>
          value={filter}
          options={[
            { label: 'Open', value: 'open' },
            { label: 'Resolved', value: 'resolved' },
            { label: 'All', value: 'all' },
          ]}
          onChange={setFilter}
        />
      </div>
      <Card variant="borderless">
        <Table<UnansweredQuestion>
          rowKey="id"
          loading={loading}
          dataSource={questions}
          size="small"
          pagination={{ pageSize: 20 }}
          columns={[
            { title: 'ID', dataIndex: 'id', width: 70 },
            { title: 'Locale', dataIndex: 'locale', width: 100, render: (l: string) => <Tag>{l}</Tag> },
            { title: 'Question', dataIndex: 'question' },
            { title: 'Cluster', dataIndex: 'clusterId', width: 140, render: (v?) => v ?? '—' },
            { title: 'Asked at', dataIndex: 'createdAt', width: 180, render: (v?) => v ?? '—' },
            {
              title: 'Resolved',
              dataIndex: 'resolved',
              width: 100,
              render: (r: boolean) =>
                r ? <Tag color="green">resolved</Tag> : <Tag color="gold">open</Tag>,
            },
            {
              title: '',
              width: 120,
              render: (_: unknown, row: UnansweredQuestion) =>
                !row.resolved && (
                  <Button
                    type="link"
                    size="small"
                    icon={<CheckOutlined />}
                    onClick={() => void resolve(row)}
                  >
                    Resolve
                  </Button>
                ),
            },
          ]}
        />
      </Card>
    </>
  );
}