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