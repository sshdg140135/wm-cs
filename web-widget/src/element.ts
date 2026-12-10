import { I18N, RTL_LOCALES, isLocale, type Locale } from './i18n';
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
  <footer class="composer">
    <textarea rows="1" aria-label="Message"></textarea>
    <button type="button" class="send" disabled></button>
  </footer>
</section>
`;

/**
 * <wm-cs-widget locale="en_US" brand="XX Logistics">
 * MVP：仅语言切换（reply_locale 语义）；发送暂为本地回显（T3.2 SSE 链路接通后替换）。
 */
export class WmCsWidget extends HTMLElement {
  static observedAttributes = ['locale', 'brand'];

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
    textarea: HTMLTextAreaElement;
    send: HTMLButtonElement;
  };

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
      textarea: this.#root.querySelector('textarea')!,
      send: this.#root.querySelector('.send')!,
    };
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
        this.#send();
      }
    });
    this.#els.send.addEventListener('click', () => this.#send());
    if (this.hasAttribute('locale')) {
      const v = this.getAttribute('locale')!;
      if (isLocale(v)) this.#locale = v;
    }
    this.#render();
  }

  attributeChangedCallback(name: string, _old: string | null, value: string | null): void {
    if (name === 'locale' && value && isLocale(value)) {
      this.#locale = value;
      this.#render();
    }
    if (name === 'brand') this.#render();
  }

  get locale(): Locale {
    return this.#locale;
  }

  set locale(v: Locale) {
    if (!isLocale(v)) return;
    this.#locale = v;
    this.setAttribute('locale', v);
    this.#render();
  }

  set open(v: boolean) {
    this.#setOpen(v);
  }

  get open(): boolean {
    return this.#open;
  }

  #setOpen(v: boolean): void {
    this.#open = v;
    this.#els.panel.dataset.open = String(v);
    this.#els.launcher.setAttribute('aria-expanded', String(v));
    if (v) this.#els.textarea.focus();
  }

  #send(): void {
    const text = this.#els.textarea.value.trim();
    if (!text) return;
    this.#appendBubble('user', text);
    this.#els.textarea.value = '';
    this.#els.send.disabled = true;
    // T3.5 骨架阶段：本地占位回复；T3.2 接通 SSE 后替换为真实机器人回复
    this.#appendBubble('bot', '(demo) Message received. Live replies arrive with the AI link-up.');
  }

  #appendBubble(who: 'user' | 'bot', text: string): void {
    const div = document.createElement('div');
    div.className = `bubble ${who}`;
    div.textContent = text;
    this.#els.messages.append(div);
    this.#els.messages.scrollTop = this.#els.messages.scrollHeight;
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

if (!customElements.get('wm-cs-widget')) {
  customElements.define('wm-cs-widget', WmCsWidget);
}