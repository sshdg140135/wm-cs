import { ApiError, type ApiResponse } from './types';

const TOKEN_KEY = 'wmcs.admin.token';
const USER_KEY = 'wmcs.admin.user';

export interface StoredUser {
  userCode: string;
  name: string;
  role: string;
}

export const session = {
  get token(): string | null {
    return localStorage.getItem(TOKEN_KEY);
  },
  get user(): StoredUser | null {
    const raw = localStorage.getItem(USER_KEY);
    if (!raw) return null;
    try {
      return JSON.parse(raw) as StoredUser;
    } catch {
      return null;
    }
  },
  save(token: string, user: StoredUser) {
    localStorage.setItem(TOKEN_KEY, token);
    localStorage.setItem(USER_KEY, JSON.stringify(user));
  },
  clear() {
    localStorage.removeItem(TOKEN_KEY);
    localStorage.removeItem(USER_KEY);
  },
};

/** 统一请求：自动带 Bearer token；401 清除会话并回登录页。 */
export async function api<T>(
  path: string,
  init: RequestInit & { skipAuthRedirect?: boolean } = {},
): Promise<T> {
  const headers = new Headers(init.headers);
  headers.set('Content-Type', 'application/json');
  const token = session.token;
  if (token) headers.set('Authorization', `Bearer ${token}`);

  const resp = await fetch(path, { ...init, headers });
  let body: ApiResponse<T> | null = null;
  try {
    body = (await resp.json()) as ApiResponse<T>;
  } catch {
    // 非 JSON 响应（如网关 502 页面）
  }

  if (!resp.ok) {
    if (resp.status === 401 && !init.skipAuthRedirect) {
      session.clear();
      window.location.assign('/login');
    }
    throw new ApiError(resp.status, body?.code ?? 'CS-SYS-500', body?.message ?? resp.statusText);
  }
  if (!body) throw new ApiError(500, 'CS-SYS-500', 'empty response');
  return body.data;
}