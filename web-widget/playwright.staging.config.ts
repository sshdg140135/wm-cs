import { defineConfig } from '@playwright/test';

/**
 * T4.4 验收：黄金路径 E2E 对 staging（本地 Docker 栈的 web 容器 :8088）执行。
 * 不拉起 Vite dev server：demo 页由 nginx 提供，/api 同源反代到 cs-server（SSE 不缓冲）。
 *
 * 用法（staging 已 up）：
 *   cd web-widget && npx playwright test --config playwright.staging.config.ts
 */
export default defineConfig({
  testDir: './e2e',
  timeout: 90_000,
  retries: 0,
  use: {
    baseURL: process.env.STAGING_WEB_URL ?? 'http://localhost:8088/demo/',
    trace: 'retain-on-failure',
  },
});
