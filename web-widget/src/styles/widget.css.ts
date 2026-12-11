/*
 * 组件样式全部作用域在 Shadow DOM 内（方案 §11.1：避免宿主污染）。
 * 主题通过宿主可覆盖的 CSS 自定义属性下发；间距统一用 logical properties 支持 RTL。
 */
export const styles = `
:host {
  --wmcs-primary: #0b6bcb;
  --wmcs-primary-contrast: #ffffff;
  --wmcs-bg: #ffffff;
  --wmcs-fg: #1c2733;
  --wmcs-muted: #64748b;
  --wmcs-border: #e2e8f0;
  --wmcs-radius: 14px;
  --wmcs-bubble-user: var(--wmcs-primary);
  --wmcs-bubble-bot: #f1f5f9;
  --wmcs-font: system-ui, -apple-system, 'Segoe UI', Roboto, sans-serif;

  position: fixed;
  inset-block-end: 20px;
  inset-inline-end: 20px;
  z-index: 2147483000;
  font-family: var(--wmcs-font);
  color: var(--wmcs-fg);
}

:host([hidden]) { display: none; }

* { box-sizing: border-box; }

.launcher {
  inline-size: 56px;
  block-size: 56px;
  border-radius: 50%;
  border: none;
  background: var(--wmcs-primary);
  color: var(--wmcs-primary-contrast);
  cursor: pointer;
  display: grid;
  place-items: center;
  box-shadow: 0 8px 24px rgb(11 107 203 / 35%);
  transition: transform 0.15s ease;
}
.launcher:hover { transform: scale(1.05); }
.launcher:focus-visible { outline: 3px solid color-mix(in srgb, var(--wmcs-primary) 45%, white); outline-offset: 2px; }
.launcher svg { inline-size: 26px; block-size: 26px; fill: currentColor; }

:host([dir='rtl']) .launcher { direction: rtl; }

.panel {
  position: absolute;
  inset-block-end: 68px;
  inset-inline-end: 0;
  inline-size: min(380px, calc(100vw - 32px));
  block-size: min(560px, calc(100vh - 120px));
  background: var(--wmcs-bg);
  border: 1px solid var(--wmcs-border);
  border-radius: var(--wmcs-radius);
  box-shadow: 0 16px 48px rgb(15 23 42 / 18%);
  display: flex;
  flex-direction: column;
  overflow: hidden;
}
.panel[data-open='false'] { display: none; }

.header {
  display: flex;
  align-items: center;
  gap: 10px;
  padding-block: 12px;
  padding-inline: 16px;
  background: var(--wmcs-primary);
  color: var(--wmcs-primary-contrast);
}
.header .avatar {
  inline-size: 34px;
  block-size: 34px;
  border-radius: 50%;
  background: rgb(255 255 255 / 20%);
  display: grid;
  place-items: center;
  font-weight: 700;
}
.header-titles { flex: 1; min-inline-size: 0; }
.header-titles .title { font-weight: 600; font-size: 15px; }
.header-titles .subtitle { font-size: 12px; opacity: 0.85; }

.lang {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 12px;
}
.lang select {
  font: inherit;
  color: inherit;
  background: rgb(255 255 255 / 16%);
  border: 1px solid rgb(255 255 255 / 35%);
  border-radius: 8px;
  padding-block: 3px;
  padding-inline: 6px;
}
.lang select option { color: #1c2733; }

.messages {
  flex: 1;
  overflow-y: auto;
  padding: 14px;
  display: flex;
  flex-direction: column;
  gap: 10px;
  background: var(--wmcs-bg);
}

.bubble {
  max-inline-size: 82%;
  padding-block: 9px;
  padding-inline: 12px;
  border-radius: 14px;
  font-size: 14px;
  line-height: 1.45;
  white-space: pre-wrap;
  overflow-wrap: anywhere;
}
.bubble.bot { align-self: flex-start; background: var(--wmcs-bubble-bot); border-start-start-radius: 4px; }
.bubble.user { align-self: flex-end; background: var(--wmcs-bubble-user); color: var(--wmcs-primary-contrast); border-start-end-radius: 4px; }

.quick {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  padding-block: 0 10px;
  padding-inline: 14px;
}
.quick button {
  font: inherit;
  font-size: 12.5px;
  color: var(--wmcs-primary);
  background: color-mix(in srgb, var(--wmcs-primary) 8%, white);
  border: 1px solid color-mix(in srgb, var(--wmcs-primary) 35%, white);
  border-radius: 999px;
  padding-block: 5px;
  padding-inline: 11px;
  cursor: pointer;
}
.quick button:hover { background: color-mix(in srgb, var(--wmcs-primary) 14%, white); }

.composer {
  display: flex;
  gap: 8px;
  border-block-start: 1px solid var(--wmcs-border);
  padding: 10px;
}
.composer textarea {
  flex: 1;
  resize: none;
  font: inherit;
  font-size: 14px;
  border: 1px solid var(--wmcs-border);
  border-radius: 10px;
  padding-block: 8px;
  padding-inline: 10px;
  min-block-size: 40px;
  max-block-size: 96px;
  background: var(--wmcs-bg);
  color: var(--wmcs-fg);
}
.composer textarea:focus { outline: 2px solid color-mix(in srgb, var(--wmcs-primary) 40%, white); border-color: var(--wmcs-primary); }
.composer button {
  font: inherit;
  font-size: 14px;
  border: none;
  border-radius: 10px;
  padding-inline: 14px;
  background: var(--wmcs-primary);
  color: var(--wmcs-primary-contrast);
  cursor: pointer;
}
.composer button:disabled { opacity: 0.5; cursor: not-allowed; }

:host([dir='rtl']) .bubble.bot { border-start-start-radius: 14px; border-start-end-radius: 4px; }
:host([dir='rtl']) .bubble.user { border-start-end-radius: 14px; border-start-start-radius: 4px; }
:host([dir='rtl']) body, :host([dir='rtl']) .messages { direction: rtl; }

/* M3-T3.7：阿语字体（Noto Naskh Arabic，宿主未加载时回落系统字体） */
:host([dir='rtl']) {
  font-family: 'Noto Naskh Arabic', 'Segoe UI', Tahoma, var(--wmcs-font);
}

/* M3-T3.6：工具步骤态 / 引用来源 / 打字指示器 */
.tool-step {
  align-self: flex-start;
  font-size: 12px;
  color: var(--wmcs-muted);
  background: color-mix(in srgb, var(--wmcs-primary) 6%, white);
  border: 1px dashed color-mix(in srgb, var(--wmcs-primary) 30%, white);
  border-radius: 999px;
  padding-block: 3px;
  padding-inline: 10px;
}

.citations {
  align-self: flex-start;
  max-inline-size: 82%;
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 5px;
  font-size: 11.5px;
  color: var(--wmcs-muted);
}
.citations .chip {
  background: color-mix(in srgb, var(--wmcs-primary) 7%, white);
  border: 1px solid color-mix(in srgb, var(--wmcs-primary) 22%, white);
  border-radius: 999px;
  padding-block: 2px;
  padding-inline: 8px;
}

.typing {
  display: flex;
  gap: 4px;
  padding-block: 4px 10px;
  padding-inline: 16px;
}
.typing[hidden] { display: none; }
.typing span {
  inline-size: 7px;
  block-size: 7px;
  border-radius: 50%;
  background: var(--wmcs-muted);
  animation: wmcs-blink 1.2s infinite ease-in-out;
}
.typing span:nth-child(2) { animation-delay: 0.15s; }
.typing span:nth-child(3) { animation-delay: 0.3s; }
@keyframes wmcs-blink {
  0%, 80%, 100% { opacity: 0.25; }
  40% { opacity: 1; }
}

/* M3-T3.6：查件富卡片 */
.card {
  align-self: flex-start;
  max-inline-size: 86%;
  border: 1px solid var(--wmcs-border);
  border-radius: 12px;
  background: var(--wmcs-bg);
  box-shadow: 0 4px 14px rgb(15 23 42 / 8%);
  padding: 10px 12px;
  font-size: 13px;
  display: flex;
  flex-direction: column;
  gap: 6px;
}
.card-head {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 8px;
}
.card-status {
  font-size: 11.5px;
  color: var(--wmcs-primary);
  background: color-mix(in srgb, var(--wmcs-primary) 10%, white);
  border-radius: 999px;
  padding-block: 2px;
  padding-inline: 8px;
  white-space: nowrap;
}
.card-eta { color: var(--wmcs-muted); font-size: 12px; }
.card-exception {
  color: #b45309;
  background: #fffbeb;
  border: 1px solid #fde68a;
  border-radius: 8px;
  padding: 6px 8px;
  font-size: 12px;
}
.card .timeline {
  list-style: none;
  margin: 0;
  padding: 0;
  display: flex;
  flex-direction: column;
  gap: 6px;
  border-inline-start: 2px solid var(--wmcs-border);
  padding-inline-start: 10px;
}
.card .timeline li { display: flex; flex-direction: column; gap: 1px; }
.card .timeline time { font-size: 11px; color: var(--wmcs-muted); }
`;
