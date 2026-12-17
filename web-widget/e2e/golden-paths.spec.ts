/**
 * T3.10 黄金路径 E2E（Playwright）：查件成功 / FAQ 直答 / 切语言生效。
 *
 * 依赖真实栈：cs-server:8080 + ai-python:8000 + MySQL/Redis/ES（make dev）。
 * 本地：npx playwright test（Vite dev server 由 webServer 配置拉起，/api 代理到 8080）。
 * CI 暂不跑本条（需要 5 容器）；本地验收记录见台账 T3.10。
 */
import { expect, test } from '@playwright/test';

const OPEN = async (page: import('@playwright/test').Page) => {
  // Shadow DOM：使用 page.evaluate 触发（Playwright 对 shadow 内部选择器支持有限）
  await page.evaluate(() => {
    const w = document.querySelector('wm-cs-widget') as HTMLElement & { shadowRoot: ShadowRoot };
    (w.shadowRoot.querySelector('.launcher') as HTMLButtonElement).click();
  });
  await page.waitForFunction(() => {
    const w = document.querySelector('wm-cs-widget') as HTMLElement & { shadowRoot: ShadowRoot };
    return w.shadowRoot.querySelector('.panel')?.getAttribute('data-open') === 'true';
  });
};

const send = async (page: import('@playwright/test').Page, text: string) => {
  await page.evaluate((value) => {
    const w = document.querySelector('wm-cs-widget') as HTMLElement & { shadowRoot: ShadowRoot };
    const sr = w.shadowRoot;
    const ta = sr.querySelector('textarea') as HTMLTextAreaElement;
    ta.value = value;
    ta.dispatchEvent(new Event('input'));
    (sr.querySelector('.send') as HTMLButtonElement).click();
  }, text);
};

const bubbles = (page: import('@playwright/test').Page) =>
  page.evaluate(() => {
    const w = document.querySelector('wm-cs-widget') as HTMLElement & { shadowRoot: ShadowRoot };
    return [...w.shadowRoot.querySelectorAll('.messages > *')].map((e) => ({
      cls: e.className,
      text: e.textContent ?? '',
    }));
  });

test.beforeEach(async ({ page }) => {
  // 相对路径：dev（Vite 根路径）与 staging（nginx /demo/）两套 baseURL 均正确解析
  await page.goto('./');
  await page.waitForFunction(() => !!document.querySelector('wm-cs-widget'));
  // staging 下等待 Widget 定义完成（widget.js 为普通 script，加载顺序在页面尾部）
  await page.waitForFunction(() => {
    const w = document.querySelector('wm-cs-widget') as HTMLElement & { shadowRoot: ShadowRoot };
    return !!w?.shadowRoot?.querySelector('.launcher');
  });
});

test('tracking card renders for a mock tracking number', async ({ page }) => {
  await OPEN(page);
  await send(page, 'where is UAE1000000002');
  await page.waitForFunction(
    () => {
      const w = document.querySelector('wm-cs-widget') as HTMLElement & { shadowRoot: ShadowRoot };
      return !!w.shadowRoot.querySelector('.card.tracking');
    },
    undefined,
    { timeout: 30000 },
  );
  const all = await bubbles(page);
  const card = all.find((b) => b.cls.includes('card tracking'));
  expect(card?.text).toContain('UAE1000000002');
  expect(all.some((b) => b.cls.includes('tool-step'))).toBeTruthy();
});

test('faq direct answer arrives as a bot reply', async ({ page }) => {
  await OPEN(page);
  const before = await page.evaluate(() => {
    const w = document.querySelector('wm-cs-widget') as HTMLElement & { shadowRoot: ShadowRoot };
    return w.shadowRoot.querySelectorAll('.bubble.bot').length;
  });
  await send(page, 'how long does delivery take?');
  await page.waitForFunction(
    (prev) => {
      const w = document.querySelector('wm-cs-widget') as HTMLElement & { shadowRoot: ShadowRoot };
      const bots = w.shadowRoot.querySelectorAll('.bubble.bot');
      return bots.length > prev && (bots[bots.length - 1].textContent ?? '').length > 20;
    },
    before,
    { timeout: 30000 },
  );
  const all = await bubbles(page);
  const botReplies = all.filter((b) => b.cls.includes('bubble bot') && b.text.length > 20);
  expect(botReplies.length).toBeGreaterThan(before);
});

test('switching to Arabic flips dir and replies in Arabic', async ({ page }) => {
  await OPEN(page);
  await page.evaluate(() => {
    const w = document.querySelector('wm-cs-widget') as HTMLElement & { shadowRoot: ShadowRoot };
    const sel = w.shadowRoot.querySelector('.lang-select') as HTMLSelectElement;
    sel.value = 'ar_SA';
    sel.dispatchEvent(new Event('change'));
  });
  await expect(page.locator('wm-cs-widget')).toHaveAttribute('dir', 'rtl');

  await send(page, 'مرحبا');
  await page.waitForFunction(
    () => {
      const w = document.querySelector('wm-cs-widget') as HTMLElement & { shadowRoot: ShadowRoot };
      const bots = [...w.shadowRoot.querySelectorAll('.bubble.bot')];
      return bots.some((b) => /[\u0600-\u06FF]/.test(b.textContent ?? ''));
    },
    undefined,
    { timeout: 30000 },
  );
  const all = await bubbles(page);
  expect(all.some((b) => /[\u0600-\u06FF]/.test(b.text))).toBeTruthy();
});
