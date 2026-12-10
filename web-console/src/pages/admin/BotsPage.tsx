import { Card, Table, Tabs, Typography } from 'antd';
import { useCallback, useEffect, useState } from 'react';
import { App as AntdApp } from 'antd';
import { api } from '../../api/client';
import type { Bot, BotVersion } from '../../api/types';
import { BotVersionsPanel } from './bots/BotVersionsPanel';

/** T1.11 Bot 版本页：Bot 列表 → 每个 Bot 的版本（发布/回滚/diff）。 */
export function BotsPage() {
  const { message } = AntdApp.useApp();
  const [bots, setBots] = useState<Bot[]>([]);
  const [loading, setLoading] = useState(false);
  const [activeBotId, setActiveBotId] = useState<number | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const list = await api<Bot[]>('/api/admin/v1/bots');
      setBots(list);
      setActiveBotId((prev) => prev ?? list[0]?.id ?? null);
    } catch (e) {
      message.error(e instanceof Error ? e.message : 'Failed to load bots');
    } finally {
      setLoading(false);
    }
  }, [message]);

  useEffect(() => {
    void load();
  }, [load]);

  const refreshCurrent = async () => {
    await load();
  };

  return (
    <>
      <Typography.Title level={4} style={{ marginTop: 0 }}>
        Bots & Versions
      </Typography.Title>
      <Typography.Paragraph type="secondary">
        Publish freezes a snapshot; rollback re-activates an earlier published version. Exactly one
        published version per bot.
      </Typography.Paragraph>
      <Card variant="borderless" title="Bots" style={{ marginBottom: 16 }}>
        <Table<Bot>
          rowKey="id"
          loading={loading}
          dataSource={bots}
          pagination={false}
          size="small"
          columns={[
            { title: 'Code', dataIndex: 'code' },
            { title: 'Name', dataIndex: 'name' },
            {
              title: 'Current version',
              dataIndex: 'currentVersion',
              width: 140,
              render: (v?: number | null) => (v == null ? '—' : `v${v}`),
            },
          ]}
        />
      </Card>
      <Tabs
        activeKey={activeBotId == null ? undefined : String(activeBotId)}
        onChange={(k) => setActiveBotId(Number(k))}
        items={bots.map((b) => ({
          key: String(b.id),
          label: `${b.code}${b.currentVersion ? ` · v${b.currentVersion}` : ''}`,
          children: (
            <BotVersionsPanel botId={b.id} onChanged={refreshCurrent} />
          ),
        }))}
      />
    </>
  );
}

export type { BotVersion };