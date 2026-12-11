/**
 * 用户端 API 客户端（M3-T3.6/T3.8，方案 §7.1 / §11.1）。
 * 纯 fetch：SSE 用 fetch + ReadableStream（带 Authorization 头，EventSource 不支持）。
 */

export type Locale = 'en_US' | 'ar_SA';

export interface SessionBootstrap {
  sessionToken: string;
  locales: { primary: string; supported: Locale[]; rtl: Locale[] };
  welcome: Record<Locale, string>;
  quickReplies: { en_US: string; ar_SA: string; action: string }[];
}

export interface ConversationInfo {
  conversationId: string;
  botVersionId: number;
  replyLocale: Locale;
  welcomeMessage: { role: string; text: string; locale: Locale; quickReplies: string[] };
}

export interface TrackingEvent {
  time: string;
  location: string;
  desc: string;
}

/** 查件富卡片（T3.6，Python tool_subgraph 输出 type=tracking）。 */
export interface TrackingCard {
  type: 'tracking';
  trackingNo: string;
  statusCode: string;
  status?: string;
  estimatedDelivery?: string;
  events?: TrackingEvent[];
  exception?: { type: string; desc: string } | null;
}

export interface HistoryMessage {
  messageId: string;
  seq: number;
  senderType: 'user' | 'bot' | 'agent' | 'system';
  contentType: string;
  content: { text?: string; citations?: Citation[]; card?: TrackingCard };
  locale: string | null;
  createdAt: string | null;
}

export interface Citation {
  type: string;
  title?: string;
  section?: string;
  faqId?: string;
  name?: string;
}

export interface TurnEvent {
  name: string;
  data: Record<string, unknown>;
}

export interface WidgetApiOptions {
  /** API 基址；默认同源。 */
  baseUrl?: string;
  fetchImpl?: typeof fetch;
}

export class WidgetApi {
  #baseUrl: string;
  #fetch: typeof fetch;

  constructor(options: WidgetApiOptions = {}) {
    this.#baseUrl = (options.baseUrl ?? '').replace(/\/$/, '');
    this.#fetch = options.fetchImpl ?? fetch.bind(globalThis);
  }

  async createSession(locale: Locale): Promise<SessionBootstrap> {
    const data = await this.#json<SessionBootstrap>('POST', '/api/u/v1/sessions', { locale });
    return data;
  }

  async createConversation(token: string, locale: Locale): Promise<ConversationInfo> {
    return this.#json<ConversationInfo>('POST', '/api/u/v1/conversations', { locale }, token);
  }

  async updateReplyLocale(token: string, cid: string, locale: Locale): Promise<{ replyLocale: Locale }> {
    return this.#json<{ replyLocale: Locale }>(
      'PUT',
      `/api/u/v1/conversations/${cid}/reply-locale`,
      { locale },
      token,
    );
  }

  /** 历史分页：afterSeq 用于断线补齐（升序），beforeSeq 用于向前翻页。 */
  async history(
    token: string,
    cid: string,
    opts: { beforeSeq?: number; afterSeq?: number; limit?: number } = {},
  ): Promise<{ messages: HistoryMessage[]; nextBeforeSeq: number; hasMore: boolean }> {
    const q = new URLSearchParams();
    if (opts.beforeSeq != null) q.set('beforeSeq', String(opts.beforeSeq));
    if (opts.afterSeq != null) q.set('afterSeq', String(opts.afterSeq));
    if (opts.limit != null) q.set('limit', String(opts.limit));
    const suffix = q.size > 0 ? `?${q.toString()}` : '';
    return this.#json('GET', `/api/u/v1/conversations/${cid}/messages${suffix}`, undefined, token);
  }

  /**
   * 发消息并解析 SSE（T3.6）。调用方逐事件消费；遇到 message.completed / error / 流结束即返回。
   * AbortSignal 支持断线重连（T3.8）。
   */
  async *sendMessage(
    token: string,
    cid: string,
    clientMsgId: string,
    text: string,
    signal?: AbortSignal,
  ): AsyncGenerator<TurnEvent> {
    const resp = await this.#fetch(`${this.#baseUrl}/api/u/v1/conversations/${cid}/messages`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        Accept: 'text/event-stream',
        Authorization: `Bearer ${token}`,
      },
      body: JSON.stringify({ clientMsgId, type: 'text', text }),
      signal,
    });
    if (!resp.ok || !resp.body) {
      const body = await resp.text().catch(() => '');
      throw new Error(`sendMessage failed: ${resp.status} ${body.slice(0, 120)}`);
    }
    yield* parseSse(resp.body);
  }

  async #json<T>(method: string, path: string, body?: unknown, token?: string): Promise<T> {
    const headers: Record<string, string> = { Accept: 'application/json' };
    if (body !== undefined) headers['Content-Type'] = 'application/json';
    if (token) headers.Authorization = `Bearer ${token}`;
    const resp = await this.#fetch(`${this.#baseUrl}${path}`, {
      method,
      headers,
      body: body === undefined ? undefined : JSON.stringify(body),
    });
    if (!resp.ok) {
      const text = await resp.text().catch(() => '');
      throw new Error(`${method} ${path} failed: ${resp.status} ${text.slice(0, 120)}`);
    }
    const envelope = (await resp.json()) as { code: string; data: T };
    return envelope.data;
  }
}

/** 解析 text/event-stream 为事件迭代器。 */
export async function* parseSse(stream: ReadableStream<Uint8Array>): AsyncGenerator<TurnEvent> {
  const reader = stream.getReader();
  const decoder = new TextDecoder();
  let buffer = '';
  try {
    for (;;) {
      const { value, done } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });
      let sep: number;
      while ((sep = buffer.indexOf('\n\n')) >= 0) {
        const block = buffer.slice(0, sep);
        buffer = buffer.slice(sep + 2);
        const event = parseBlock(block);
        if (event) yield event;
      }
    }
    // 流尾残留（无结尾空行）
    const tail = parseBlock(buffer);
    if (tail) yield tail;
  } finally {
    reader.releaseLock();
  }
}

function parseBlock(block: string): TurnEvent | null {
  let name = '';
  const dataLines: string[] = [];
  for (const line of block.split('\n')) {
    if (line.startsWith('event:')) name = line.slice(6).trim();
    else if (line.startsWith('data:')) dataLines.push(line.slice(5).trim());
  }
  if (!name) return null;
  let data: Record<string, unknown> = {};
  if (dataLines.length > 0) {
    try {
      data = JSON.parse(dataLines.join('\n')) as Record<string, unknown>;
    } catch {
      data = {};
    }
  }
  return { name, data };
}