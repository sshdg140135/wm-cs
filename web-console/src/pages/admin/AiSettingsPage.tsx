import { SaveOutlined } from '@ant-design/icons';
import {
  App as AntdApp,
  Button,
  Card,
  Col,
  Form,
  Input,
  InputNumber,
  Row,
  Select,
  Switch,
  Typography,
} from 'antd';
import { useCallback, useEffect, useState } from 'react';
import { api } from '../../api/client';

/* M3-T3.11 AI 配置后台化：LLM / 向量模型 / 重排模型 / 知识库业务参数四组。 */

interface LlmConfig {
  provider?: string;
  baseUrl?: string;
  apiKey?: string;
  modelSmall?: string;
  modelMedium?: string;
  modelLarge?: string;
  modelFallback?: string;
  temperature?: number;
  timeoutSeconds?: number;
}

interface EmbeddingConfig {
  provider?: string;
  baseUrl?: string;
  apiKey?: string;
  model?: string;
  dims?: number;
}

interface RerankConfig {
  enabled?: boolean;
  baseUrl?: string;
  apiKey?: string;
  model?: string;
  topN?: number;
  timeoutSeconds?: number;
}

interface KbSettings {
  retrievalTopN?: number;
  topKEach?: number;
  faqDirectThreshold?: number;
  faqSuggestThreshold?: number;
  chunkMaxTokens?: number;
  chunkOverlapTokens?: number;
  maxSuggestions?: number;
}

interface AiConfigBundle {
  ai_llm: LlmConfig;
  ai_embedding: EmbeddingConfig;
  ai_rerank: RerankConfig;
  kb_settings: KbSettings;
}

type SectionKey = keyof AiConfigBundle;

const SECTION_META: Record<SectionKey, { title: string; hint: string }> = {
  ai_llm: {
    title: 'LLM 网关',
    hint: '答案生成 / 意图识别 / 翻译。API Key 留空 = 使用服务端环境变量（Secret）；显示 **** 表示已配置。',
  },
  ai_embedding: {
    title: '向量模型',
    hint: '知识库检索向量化（DashScope 原生 API）。provider=dev 为无 Key 联调伪向量，禁止生产使用。',
  },
  ai_rerank: {
    title: '重排模型',
    hint: '检索结果重排（DashScope text-rerank）。关闭后按 RRF 融合顺序截断。',
  },
  kb_settings: {
    title: '知识库业务参数',
    hint: '检索规模 / FAQ 直答阈值 / 切分预算。修改后 30 秒内热生效，无需重启。',
  },
};

export function AiSettingsPage() {
  const { message } = AntdApp.useApp();
  const [bundle, setBundle] = useState<AiConfigBundle | null>(null);
  const [loading, setLoading] = useState(false);
  const [saving, setSaving] = useState(false);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      setBundle(await api<AiConfigBundle>('/api/admin/v1/ai-config'));
    } catch (e) {
      message.error(e instanceof Error ? e.message : 'Failed to load AI config');
    } finally {
      setLoading(false);
    }
  }, [message]);

  useEffect(() => {
    void load();
  }, [load]);

  const save = async (key: SectionKey, value: unknown) => {
    setSaving(true);
    try {
      const updated = await api<Record<string, unknown>>(`/api/admin/v1/ai-config/${key}`, {
        method: 'PUT',
        body: JSON.stringify({ value }),
      });
      setBundle((prev) => (prev ? { ...prev, [key]: updated } : prev));
      message.success(`${SECTION_META[key].title} 已保存，30 秒内热生效`);
    } catch (e) {
      message.error(e instanceof Error ? e.message : 'Save failed');
    } finally {
      setSaving(false);
    }
  };

  return (
    <div>
      <Typography.Title level={4} style={{ marginTop: 0 }}>
        AI Settings
      </Typography.Title>
      <Typography.Paragraph type="secondary" style={{ marginTop: -8 }}>
        AI 依赖配置（LLM / 向量 / 重排 / 知识库参数）。密钥字段写 **** 或留空即保留原值；其余字段保存后
        30 秒内由 AI 服务热加载。
      </Typography.Paragraph>
      <Row gutter={[16, 16]}>
        {bundle &&
          (Object.keys(SECTION_META) as SectionKey[]).map((key) => (
            <Col xs={24} xl={12} key={key}>
              <Card
                title={SECTION_META[key].title}
                extra={
                  <Typography.Text type="secondary" style={{ fontSize: 12 }}>
                    {key}
                  </Typography.Text>
                }
                loading={loading}
              >
                <Typography.Paragraph type="secondary" style={{ fontSize: 12 }}>
                  {SECTION_META[key].hint}
                </Typography.Paragraph>
                <ConfigForm
                  section={key}
                  value={bundle[key] as Record<string, unknown>}
                  saving={saving}
                  onSave={(v) => void save(key, v)}
                />
              </Card>
            </Col>
          ))}
      </Row>
    </div>
  );
}

function ConfigForm({
  section,
  value,
  saving,
  onSave,
}: {
  section: SectionKey;
  value: Record<string, unknown>;
  saving: boolean;
  onSave: (v: Record<string, unknown>) => void;
}) {
  const [form] = Form.useForm<Record<string, unknown>>();

  useEffect(() => {
    form.setFieldsValue(value as never);
  }, [form, value]);

  return (
    <Form form={form} layout="vertical" onFinish={onSave} size="small">
      {section === 'ai_llm' && (
        <>
          <Row gutter={12}>
            <Col span={12}>
              <Form.Item label="Provider" name="provider">
                <Select options={[{ value: 'openai' }, { value: 'compatible' }]} />
              </Form.Item>
            </Col>
            <Col span={12}>
              <Form.Item label="Base URL" name="baseUrl">
                <Input placeholder="https://api.openai.com/v1" />
              </Form.Item>
            </Col>
          </Row>
          <Form.Item label="API Key" name="apiKey">
            <Input.Password placeholder="留空 = 使用服务端 Secret" autoComplete="new-password" />
          </Form.Item>
          <Row gutter={12}>
            <Col span={12}>
              <Form.Item label="Small（意图/翻译）" name="modelSmall">
                <Input />
              </Form.Item>
            </Col>
            <Col span={12}>
              <Form.Item label="Medium（工具解释）" name="modelMedium">
                <Input />
              </Form.Item>
            </Col>
            <Col span={12}>
              <Form.Item label="Large（RAG 生成）" name="modelLarge">
                <Input />
              </Form.Item>
            </Col>
            <Col span={12}>
              <Form.Item label="Fallback" name="modelFallback">
                <Input />
              </Form.Item>
            </Col>
            <Col span={12}>
              <Form.Item label="Temperature" name="temperature">
                <InputNumber min={0} max={2} step={0.1} style={{ width: '100%' }} />
              </Form.Item>
            </Col>
            <Col span={12}>
              <Form.Item label="超时（秒）" name="timeoutSeconds">
                <InputNumber min={1} max={300} style={{ width: '100%' }} />
              </Form.Item>
            </Col>
          </Row>
        </>
      )}
      {section === 'ai_embedding' && (
        <>
          <Row gutter={12}>
            <Col span={12}>
              <Form.Item label="Provider" name="provider">
                <Select
                  options={[
                    { label: 'dashscope（生产）', value: 'dashscope' },
                    { label: 'dev（伪向量，仅联调）', value: 'dev' },
                  ]}
                />
              </Form.Item>
            </Col>
            <Col span={12}>
              <Form.Item label="Base URL" name="baseUrl">
                <Input />
              </Form.Item>
            </Col>
          </Row>
          <Form.Item label="API Key" name="apiKey">
            <Input.Password placeholder="留空 = 使用服务端 Secret" autoComplete="new-password" />
          </Form.Item>
          <Row gutter={12}>
            <Col span={12}>
              <Form.Item label="模型" name="model">
                <Input />
              </Form.Item>
            </Col>
            <Col span={12}>
              <Form.Item label="维度" name="dims">
                <InputNumber min={64} max={4096} style={{ width: '100%' }} />
              </Form.Item>
            </Col>
          </Row>
        </>
      )}
      {section === 'ai_rerank' && (
        <>
          <Form.Item label="启用重排" name="enabled" valuePropName="checked">
            <Switch />
          </Form.Item>
          <Row gutter={12}>
            <Col span={12}>
              <Form.Item label="Base URL" name="baseUrl">
                <Input />
              </Form.Item>
            </Col>
            <Col span={12}>
              <Form.Item label="模型" name="model">
                <Input />
              </Form.Item>
            </Col>
          </Row>
          <Form.Item label="API Key" name="apiKey">
            <Input.Password placeholder="留空 = 使用服务端 Secret" autoComplete="new-password" />
          </Form.Item>
          <Row gutter={12}>
            <Col span={12}>
              <Form.Item label="重排保留条数 topN" name="topN">
                <InputNumber min={1} max={20} style={{ width: '100%' }} />
              </Form.Item>
            </Col>
            <Col span={12}>
              <Form.Item label="超时（秒）" name="timeoutSeconds">
                <InputNumber min={0.5} max={30} step={0.5} style={{ width: '100%' }} />
              </Form.Item>
            </Col>
          </Row>
        </>
      )}
      {section === 'kb_settings' && (
        <Row gutter={12}>
          <Col span={12}>
            <Form.Item label="检索召回条数 retrievalTopN" name="retrievalTopN">
              <InputNumber min={1} max={100} style={{ width: '100%' }} />
            </Form.Item>
          </Col>
          <Col span={12}>
            <Form.Item label="单路召回 topKEach" name="topKEach">
              <InputNumber min={1} max={200} style={{ width: '100%' }} />
            </Form.Item>
          </Col>
          <Col span={12}>
            <Form.Item label="FAQ 直答阈值" name="faqDirectThreshold">
              <InputNumber min={0} max={1} step={0.01} style={{ width: '100%' }} />
            </Form.Item>
          </Col>
          <Col span={12}>
            <Form.Item label="FAQ 引导阈值" name="faqSuggestThreshold">
              <InputNumber min={0} max={1} step={0.01} style={{ width: '100%' }} />
            </Form.Item>
          </Col>
          <Col span={12}>
            <Form.Item label="切分上限（tokens）" name="chunkMaxTokens">
              <InputNumber min={100} max={4000} style={{ width: '100%' }} />
            </Form.Item>
          </Col>
          <Col span={12}>
            <Form.Item label="切分重叠（tokens）" name="chunkOverlapTokens">
              <InputNumber min={0} max={1000} style={{ width: '100%' }} />
            </Form.Item>
          </Col>
          <Col span={12}>
            <Form.Item label="FAQ 建议条数" name="maxSuggestions">
              <InputNumber min={1} max={10} style={{ width: '100%' }} />
            </Form.Item>
          </Col>
        </Row>
      )}
      <Button type="primary" htmlType="submit" icon={<SaveOutlined />} loading={saving}>
        Save
      </Button>
    </Form>
  );
}
