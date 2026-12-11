import {
  WidgetApi,
  type Citation,
  type ConversationInfo,
  type HistoryMessage,
  type Locale,
  type SessionBootstrap,
  type TrackingCard,
  type TurnEvent,
} from './api';
import { I18N, RTL_LOCALES, isLocale } from './i18n';
import { styles } from './styles/widget.css';

const TEMPLATE = `
<button class="launcher" part="launcher" aria-label="Open chat" aria-expanded="false">
  <svg viewBox="0 0 24 24" aria-hidden="true">
    <path d="M4 4h16a2 2 0 0 1 2 2v9a2 2 0 0 1-2 2H9l-5 4v-4H4a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2z"/>
  </svg>
</button>
<section class="panel" part="panel" data-open="false" role="dialog" aria-label="Chat panel">
  <header class="header">
    <div class="avatar" aria-hidden="true">L</div>
    <div class="header-titles">
      <div class="title"></div>
      <div class="subtitle"></div>
    </div>
    <label class="lang">
      <span class="lang-label"></span>
      <select class="lang-select" aria-label="Language">
        <option value="en_US">English</option>
        <option value="ar_SA">العربية</option>
      </select>
    </label>
  </header>
  <div class="messages" role="log" aria-live="polite"></div>
  <div class="quick" hidden></div>
  <div class="typing" hidden><span></span><span></span><span></span></div>
  <footer class="composer">
    <textarea rows="1" aria-label="Message"></textarea>
    <button type="button" class="send" disabled></button>
  </footer>
</section>
`;

type BubbleKind = 'user' | 'bot';

interface Bubble {
  el: HTMLElement;
  text: string;
  typingTimer?: ReturnType<typeof setInterval>;
}

/**
 * <wm-cs-widget locale="en_US" brand="XX Logistics" api-base="http://localhost:8080">
 *
 * 用户端聊天组件（M3：T3.5 骨架 + T3.6 流式渲染 + T3.7 RTL + T3.8 重连降级 + T3.9 demo 页）。
 * 会话：首次打开时创建匿名会话（sessionToken 存 localStorage），之后恢复。
 * SSE 连续失败 3 次 → 轮询 GET messages?afterSeq= 降级补齐。
 */
export class WmCsWidget extends HTMLElement {
  static observedAttributes = ['locale', 'brand', 'api-base'];

  #locale: Locale = 'en_US';
  #open = false;
  #welcomeShown = false;
  #root: ShadowRoot;
  #els!: {
    launcher: HTMLButtonElement;
    panel: HTMLElement;
    title: HTMLElement;
    subtitle: HTMLElement;
    langLabel: HTMLElement;
    langSelect: HTMLSelectElement;
    messages: HTMLElement;
    quick: HTMLElement;
    typing: HTMLElement;
    textarea: HTMLTextAreaElement;
    send: HTMLButtonElement;
  };

  #api: WidgetApi | null = null;
  #token: string | null = null;
  #bootstrap: SessionBootstrap | null = null;
  #conversation: ConversationInfo | null = null;
  #current: Bubble | null = null;
  #turnEls: HTMLElement[] = [];
  #lastSeq = 0;
  #sseFailures = 0;
  #pendingMsgId: string | null = null;

  constructor() {
    super();
    this.#root = this.attachShadow({ mode: 'open' });
    const style = document.createElement('style');
    style.textContent = styles;
    this.#root.append(style);
    const wrapper = document.createElement('div');
    wrapper.innerHTML = TEMPLATE;
    this.#root.append(...wrapper.childNodes);
    this.#els = {
      launcher: this.#root.querySelector('.launcher')!,
      panel: this.#root.querySelector('.panel')!,
      title: this.#root.querySelector('.title')!,
      subtitle: this.#root.querySelector('.subtitle')!,
      langLabel: this.#root.querySelector('.lang-label')!,
      langSelect: this.#root.querySelector('.lang-select')!,
      messages: this.#root.querySelector('.messages')!,
      quick: this.#root.querySelector('.quick')!,
      typing: this.#root.querySelector('.typing')!,
      textarea: this.#root.querySelector('textarea')!,
      send: this.#root.querySelector('.send')!,
    };
  }

  get locale(): Locale {
    return this.#locale;
  }

  set locale(v: Locale) {
    if (!isLocale(v)) return;
    this.#locale = v;
    this.setAttribute('locale', v);
    this.#render();
    void this.#pushReplyLocale(v);
  }

  set open(v: boolean) {
    this.#setOpen(v);
  }

  get open(): boolean {
    return this.#open;
  }

  connectedCallback(): void {
    this.#els.launcher.addEventListener('click', () => this.#setOpen(!this.#open));
    this.#els.langSelect.addEventListener('change', () => {
      const v = this.#els.langSelect.value;
      if (isLocale(v)) this.locale = v;
    });
    this.#els.textarea.addEventListener('input', () => {
      this.#els.send.disabled = this.#els.textarea.value.trim().length === 0;
      this.#els.textarea.style.height = 'auto';
      this.#els.textarea.style.height = `${Math.min(this.#els.textarea.scrollHeight, 96)}px`;
    });
    this.#els.textarea.addEventListener('keydown', (e) => {
      if (e.key === 'Enter' && !e.shiftKey) {
        e.preventDefault();
        void this.#send();
      }
    });
    this.#els.send.addEventListener('click', () => void this.#send());
    if (this.hasAttribute('locale')) {
      const v = this.getAttribute('locale')!;
      if (isLocale(v)) this.#locale = v;
    }
    this.#render();
  }

  attributeChangedCallback(name: string, _old: string | null, value: string | null): void {
    if (name === 'locale' && value && isLocale(value) && value !== this.#locale) {
      this.#locale = value;
      this.#render();
      void this.#pushReplyLocale(value);
    }
    if (name === 'brand' || name === 'api-base') this.#render();
  }

  get #apiBase(): string {
    if (this.hasAttribute('api-base')) return this.getAttribute('api-base')!;
    return typeof location !== 'undefined' ? location.origin : '';
  }

  #ensureApi(): WidgetApi {
    if (!this.#api) this.#api = new WidgetApi({ baseUrl: this.#apiBase });
    return this.#api;
  }

  #setOpen(v: boolean): void {
    this.#open = v;
    this.#els.panel.dataset.open = String(v);
    this.#els.launcher.setAttribute('aria-expanded', String(v));
    if (v) {
      this.#els.textarea.focus();
      void this.#ensureSession();
    }
  }

  /** 打开面板时确保匿名会话存在（token 存 localStorage，页面刷新可恢复）。 */
  async #ensureSession(): Promise<void> {
    const g = globalThis as unknown as {
      localStorage?: { getItem(k: string): string | null; setItem(k: string, v: string): void };
    };
    try {
      const api = this.#ensureApi();
      const key = `wmcs:session:${this.#apiBase}`;
      const cached = g.localStorage?.getItem(key) ?? null;
      const stored = cached ? (JSON.parse(cached) as { token: string; cid: string | null }) : null;
      if (stored?.token) {
        this.#token = stored.token;
        if (stored.cid) {
          // 恢复已有会话：拉历史补齐（§11.1 断线重连）
          this.#conversation = {
            conversationId: stored.cid,
            botVersionId: 0,
            replyLocale: this.#locale,
            welcomeMessage: { role: 'bot', text: '', locale: this.#locale, quickReplies: [] },
          };
          await this.#restoreHistory();
          return;
        }
        this.#bootstrap = await api.createSession(this.#locale);
        this.#token = this.#bootstrap.sessionToken;
      } else {
        this.#bootstrap = await api.createSession(this.#locale);
        this.#token = this.#bootstrap.sessionToken;
      }
      const conversation = await api.createConversation(this.#token, this.#locale);
      this.#conversation = conversation;
      g.localStorage?.setItem(key, JSON.stringify({ token: this.#token, cid: conversation.conversationId }));
      if (conversation.welcomeMessage.text && !this.#welcomeShown) {
        this.#appendBubble('bot', conversation.welcomeMessage.text);
        this.#welcomeShown = true;
      }
    } catch {
      // 网络未通：保留本地欢迎语；发送时再试
    }
  }

  async #restoreHistory(): Promise<void> {
    if (!this.#token || !this.#conversation) return;
    try {
      const page = await this.#ensureApi().history(this.#token, this.#conversation.conversationId, {
        afterSeq: 0,
        limit: 100,
      });
      if (page.messages.length === 0) return;
      this.#els.messages.replaceChildren();
      for (const m of page.messages) this.#appendHistory(m);
      this.#lastSeq = page.messages[page.messages.length - 1].seq;
      this.#welcomeShown = true;
    } catch {
      // 历史不可用：留空
    }
  }

  #appendHistory(m: HistoryMessage): void {
    const text = m.content.text ?? '';
    if (!text && !m.content.card) return;
    const el = this.#appendBubble(m.senderType === 'user' ? 'user' : 'bot', text);
    if (m.content.citations?.length) this.#renderCitations(el, m.content.citations);
    if (m.content.card) this.#renderTrackingCard(m.content.card);
  }

  async #pushReplyLocale(locale: Locale): Promise<void> {
    if (!this.#token || !this.#conversation) return;
    try {
      await this.#ensureApi().updateReplyLocale(this.#token, this.#conversation.conversationId, locale);
      this.#conversation.replyLocale = locale;
    } catch {
      // 离线：仅本地切换
    }
  }

  async #send(): Promise<void> {
    const text = this.#els.textarea.value.trim();
    if (!text) return;
    this.#els.textarea.value = '';
    this.#els.send.disabled = true;

    if (!this.#token || !this.#conversation) {
      await this.#ensureSession();
    }
    if (!this.#token || !this.#conversation) {
      this.#appendBubble('bot', I18N[this.#locale].offline);
      return;
    }

    this.#appendBubble('user', text);
    this.#pendingMsgId = cryptoRandomId();
    this.#setTyping(true);
    await this.#runTurn(this.#pendingMsgId, text);
  }

  async #runTurn(clientMsgId: string, text: string): Promise<void> {
    const token = this.#token!;
    const conversation = this.#conversation!;
    this.#current = null;
    this.#turnEls = [];
    try {
      const stream = this.#ensureApi().sendMessage(
        token,
        conversation.conversationId,
        clientMsgId,
        text,
      );
      for await (const event of stream) {
        this.#handleEvent(event);
      }
      this.#sseFailures = 0;
    } catch {
      this.#sseFailures += 1;
      // 清掉本轮半成品气泡，避免重试时重复渲染
      for (const el of this.#turnEls) el.remove();
      this.#turnEls = [];
      this.#current = null;
      if (this.#sseFailures >= 3) {
        await this.#pollFallback();
      } else {
        await this.#runTurn(clientMsgId, text); // 立即重试 1 次（同 clientMsgId 由服务端幂等）
        return;
      }
    } finally {
      this.#setTyping(false);
      this.#pendingMsgId = null;
    }
  }

  /** T3.8：SSE 连续失败 3 次 → 轮询补齐（afterSeq 增量）。 */
  async #pollFallback(): Promise<void> {
    this.#appendBubble('bot', I18N[this.#locale].reconnecting);
    try {
      if (!this.#token || !this.#conversation) return;
      const page = await this.#ensureApi().history(this.#token, this.#conversation.conversationId, {
        afterSeq: this.#lastSeq,
      });
      for (const m of page.messages) {
        if (m.seq > this.#lastSeq) {
          this.#appendHistory(m);
          this.#lastSeq = m.seq;
        }
      }
      this.#sseFailures = 0;
    } catch {
      this.#appendBubble('bot', I18N[this.#locale].offline);
    }
  }

  #handleEvent(event: TurnEvent): void {
    const data = event.data as {
      messageId?: string;
      text?: string;
      name?: string;
      status?: string;
      title?: string;
      section?: string;
      seq?: number;
      locale?: string;
      reply?: string;
      citations?: Citation[];
      card?: TrackingCard | null;
    };
    switch (event.name) {
      case 'message.started': {
        const el = this.#appendBubble('bot', '');
        this.#turnEls.push(el);
        const bubble: Bubble = { el, text: '' };
        this.#current = bubble;
        break;
      }
      case 'message.delta': {
        if (!this.#current) {
          const el = this.#appendBubble('bot', '');
          this.#turnEls.push(el);
          this.#current = { el, text: '' };
        }
        this.#typeText(this.#current, data.text ?? '');
        break;
      }
      case 'tool.step': {
        this.#renderToolStep(data.name ?? '', data.status ?? '');
        break;
      }
      case 'citation': {
        if (this.#current && data.title) {
          this.#renderCitations(this.#current.el, [
            { type: 'article', title: data.title, section: data.section },
          ]);
        }
        break;
      }
      case 'message.completed': {
        if (this.#current) {
          this.#finishTyping(this.#current, data.reply);
          if (data.citations?.length) this.#renderCitations(this.#current.el, data.citations);
        }
        if (data.card) this.#renderTrackingCard(data.card);
        if (data.seq != null) this.#lastSeq = data.seq;
        break;
      }
      case 'error': {
        this.#appendBubble('bot', I18N[this.#locale].errorGeneric);
        break;
      }
      default:
        break;
    }
  }

  #typeText(bubble: Bubble, piece: string): void {
    bubble.text += piece;
    this.#els.messages.scrollTop = this.#els.messages.scrollHeight;
    if (bubble.typingTimer) clearInterval(bubble.typingTimer);
    const target = bubble.text;
    let shown = Number(bubble.el.dataset.shown ?? bubble.el.textContent?.length ?? 0);
    bubble.typingTimer = setInterval(() => {
      shown = Math.min(shown + 2, target.length);
      bubble.el.dataset.shown = String(shown);
      bubble.el.textContent = target.slice(0, shown);
      this.#els.messages.scrollTop = this.#els.messages.scrollHeight;
      if (shown >= target.length && bubble.typingTimer) {
        clearInterval(bubble.typingTimer);
        bubble.typingTimer = undefined;
      }
    }, 16);
  }

  #finishTyping(bubble: Bubble, finalText?: string): void {
    if (finalText && finalText !== bubble.text) bubble.text = finalText;
    if (bubble.typingTimer) {
      clearInterval(bubble.typingTimer);
      bubble.typingTimer = undefined;
    }
    bubble.el.dataset.shown = '';
    bubble.el.textContent = bubble.text;
  }

  #renderToolStep(name: string, status: string): void {
    const t = I18N[this.#locale];
    const label = `${t.toolStep} ${name} · ${status}`;
    let step = this.#els.messages.querySelector<HTMLElement>('.tool-step:last-child');
    if (!step || step.dataset.name !== name) {
      step = document.createElement('div');
      step.className = 'tool-step';
      step.dataset.name = name;
      this.#els.messages.append(step);
    }
    step.textContent = label;
    this.#els.messages.scrollTop = this.#els.messages.scrollHeight;
  }

  #renderCitations(bubbleEl: HTMLElement, citations: Citation[]): void {
    const t = I18N[this.#locale];
    const box = document.createElement('div');
    box.className = 'citations';
    const heading = document.createElement('span');
    heading.textContent = `${t.sources}: `;
    box.append(heading);
    for (const c of citations) {
      const chip = document.createElement('span');
      chip.className = 'chip';
      chip.textContent = [c.title ?? c.name ?? '', c.section ?? ''].filter(Boolean).join(' · ');
      box.append(chip);
    }
    bubbleEl.after(box);
  }

  /** T3.6：查件富卡片（轨迹时间线 + 状态 + 预计送达；异常标记）。 */
  #renderTrackingCard(card: TrackingCard): void {
    const t = I18N[this.#locale];
    const box = document.createElement('div');
    box.className = 'card tracking';
    const head = document.createElement('div');
    head.className = 'card-head';
    const title = document.createElement('strong');
    title.textContent = `${t.trackingTitle} · ${card.trackingNo}`;
    const status = document.createElement('span');
    status.className = 'card-status';
    status.textContent = card.status ?? card.statusCode;
    head.append(title, status);
    box.append(head);

    if (card.estimatedDelivery) {
      const eta = document.createElement('div');
      eta.className = 'card-eta';
      eta.textContent = `${t.estimatedDelivery}: ${card.estimatedDelivery}`;
      box.append(eta);
    }
    if (card.exception?.desc) {
      const ex = document.createElement('div');
      ex.className = 'card-exception';
      ex.textContent = `⚠ ${card.exception.desc}`;
      box.append(ex);
    }
    if (card.events?.length) {
      const timeline = document.createElement('ul');
      timeline.className = 'timeline';
      for (const ev of card.events) {
        const li = document.createElement('li');
        const time = document.createElement('time');
        time.textContent = ev.time.replace('T', ' ').replace('Z', '');
        const desc = document.createElement('span');
        desc.textContent = `${ev.desc} — ${ev.location}`;
        li.append(time, desc);
        timeline.append(li);
      }
      box.append(timeline);
    }
    this.#els.messages.append(box);
    this.#els.messages.scrollTop = this.#els.messages.scrollHeight;
  }

  #appendBubble(who: BubbleKind, text: string): HTMLElement {
    const div = document.createElement('div');
    div.className = `bubble ${who}`;
    div.textContent = text;
    this.#els.messages.append(div);
    this.#els.messages.scrollTop = this.#els.messages.scrollHeight;
    return div;
  }

  #setTyping(v: boolean): void {
    this.#els.typing.hidden = !v;
  }

  #render(): void {
    const t = I18N[this.#locale];
    const brand = this.getAttribute('brand') ?? '';
    const rtl = RTL_LOCALES.has(this.#locale);
    this.setAttribute('dir', rtl ? 'rtl' : 'ltr');
    this.#els.langSelect.value = this.#locale;
    this.#els.title.textContent = brand || t.title;
    this.#els.subtitle.textContent = t.subtitle;
    this.#els.langLabel.textContent = t.languageLabel;
    this.#els.textarea.placeholder = t.placeholder;
    this.#els.send.textContent = t.send;
    this.#els.launcher.setAttribute('aria-label', t.title);

    // 切语言只影响后续回复，历史消息保持原样（design.md §5.1）；欢迎语仅首次展示
    if (!this.#welcomeShown) {
      this.#appendBubble('bot', t.welcome);
      this.#welcomeShown = true;
    }

    this.#els.quick.replaceChildren();
    this.#els.quick.hidden = t.quickReplies.length === 0;
    for (const q of t.quickReplies) {
      const b = document.createElement('button');
      b.type = 'button';
      b.textContent = q;
      b.addEventListener('click', () => {
        this.#els.textarea.value = q;
        this.#els.send.disabled = false;
        this.#els.textarea.focus();
      });
      this.#els.quick.append(b);
    }
  }
}

function cryptoRandomId(): string {
  const g = globalThis as unknown as { crypto?: { randomUUID(): string } };
  if (g.crypto?.randomUUID) return g.crypto.randomUUID();
  return `m-${Date.now()}-${Math.random().toString(36).slice(2, 10)}`;
}

if (!customElements.get('wm-cs-widget')) {
  customElements.define('wm-cs-widget', WmCsWidget);
}