import { defineConfig } from 'vite';
import { resolve } from 'node:path';

export default defineConfig({
  build: {
    lib: {
      entry: resolve(__dirname, 'src/index.ts'),
      name: 'WmCsWidget',
      formats: ['iife'],
      fileName: () => 'widget.js',
    },
    target: 'es2022',
    sourcemap: true,
  },
  server: {
    port: 5174,
    // 本地联调：/api 代理到 cs-server（T3.9 demo 页直接同源调用）
    proxy: {
      '/api': {
        target: 'http://localhost:8080',
        changeOrigin: true,
      },
    },
  },
});