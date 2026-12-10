/** 与 api/openapi-admin.yaml 对齐的管理端类型。 */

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