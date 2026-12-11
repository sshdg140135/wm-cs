/** 与 api/openapi-admin.yaml 对齐的管理端类型（S1 段：config）。 */

export interface ApiResponse<T> {
  code: string;
  message: string;
  traceId: string;
  data: T;
}

export interface LoginResponse {
  token: string;
  user: {
    userCode: string;
    name: string;
    role: 'admin' | 'supervisor' | 'agent';
  };
}

export interface ConfigEntry {
  key: string;
  value: unknown;
  version: number;
  updatedBy: string;
  updatedAt?: string | null;
}

export class ApiError extends Error {
  constructor(
    readonly status: number,
    readonly code: string,
    message: string,
  ) {
    super(message);
    this.name = 'ApiError';
  }
}

export interface Bot {
  id: number;
  code: string;
  name: string;
  status: number;
  currentVersionId?: number | null;
  currentVersion?: number | null;
  updatedAt?: string | null;
}

export type BotVersionStatus = 'draft' | 'published' | 'archived';

export interface BotVersionDraft {
  flowRef: string;
  promptSetRef: string;
  modelPolicy: Record<string, unknown>;
  thresholds: Record<string, unknown>;
  tools: Array<Record<string, unknown>>;
  handoffRuleSetRef: string;
}

export interface BotVersion extends BotVersionDraft {
  id: number;
  botId: number;
  version: number;
  snapshot: Record<string, unknown>;
  status: BotVersionStatus;
  publishedAt?: string | null;
  createdBy?: string;
  createdAt?: string;
}

export interface DiffEntry {
  field: string;
  from: unknown;
  to: unknown;
  changed: boolean;
}

export interface VersionDiff {
  botId: number;
  from: BotVersion;
  to: BotVersion;
  fields: DiffEntry[];
}

export type VersionStatus = 'draft' | 'published' | 'archived';

export interface Prompt {
  id: number;
  code: string;
  scene: string;
  locale: string;
  content: string;
  version: number;
  status: VersionStatus;
  createdAt?: string;
}

export interface PromptDraft {
  code: string;
  scene: string;
  locale: string;
  content: string;
}

export type ToolFault = 'none' | 'timeout' | 'error' | 'empty';

export interface Tool {
  id: number;
  code: string;
  contract: Record<string, unknown>;
  mode: 'mock' | 'real';
  mockFault: ToolFault;
  status: number;
  updatedAt?: string | null;
}

export interface ToolDraft {
  code: string;
  contract: Record<string, unknown>;
  mode?: 'mock' | 'real';
  mockFault?: ToolFault;
}

/* ---------- S3 知识库（T1.12 三页） ---------- */

export type ReviewState = 'draft' | 'reviewed' | 'stale';

export interface KbArticleVersion {
  id: number;
  articleId: number;
  locale: string;
  title: string;
  contentMd: string;
  version: number;
  reviewState: ReviewState;
  publishedAt?: string | null;
  createdAt?: string | null;
}

export interface KbArticle {
  id: number;
  category?: string | null;
  tags: string[];
  status: VersionStatus;
  currentVersionId?: number | null;
  currentVersion?: number | null;
  locale?: string | null;
  title?: string | null;
  createdBy?: string;
  createdAt?: string | null;
  updatedAt?: string | null;
  versions: KbArticleVersion[];
}

export interface KbArticleDraft {
  category?: string;
  tags?: string[];
  locale: string;
  title: string;
  contentMd: string;
}

export interface FaqVariant {
  id: number;
  locale: string;
  question: string;
}

export interface FaqAnswer {
  id: number;
  locale: string;
  answerMd: string;
}

export interface FaqEntry {
  id: number;
  category?: string | null;
  priority: number;
  status: VersionStatus;
  effectiveFrom?: string | null;
  effectiveTo?: string | null;
  createdAt?: string | null;
  updatedAt?: string | null;
  variants: FaqVariant[];
  answers: FaqAnswer[];
}

export interface FaqDraft {
  category?: string;
  priority?: number;
  effectiveFrom?: string | null;
  effectiveTo?: string | null;
  variants: Array<{ locale: string; question: string }>;
  answers: Array<{ locale: string; answerMd: string }>;
}

export interface UnansweredQuestion {
  id: number;
  locale: string;
  question: string;
  clusterId?: string | null;
  resolved: boolean;
  createdAt?: string | null;
}