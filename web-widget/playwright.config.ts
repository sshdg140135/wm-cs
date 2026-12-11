import { defineConfig } from '@playwright/test';

/** T3.10：黄金路径 E2E（依赖真实栈；Vite dev server 自动拉起，/api 代理到 cs-server:8080）。 */
export default defineConfig({
  testDir: './e2e',
  timeout: 60_000,
  retries: 0,
  use: {
    baseURL: 'http://localhost:5174',
    trace: 'retain-on-failure',
  },
  webServer: {
    command: 'npm run dev',
    url: 'http://localhost:5174',
    reuseExistingServer: true,
    timeout: 60_000,
  },
});
