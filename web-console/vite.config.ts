import react from '@vitejs/plugin-react';
import { defineConfig } from 'vite';

// 本地开发：/api 反代到本机 cs-server，避免跨域配置
export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: {
      '/api': { target: 'http://localhost:8080', changeOrigin: true },
    },
  },
});