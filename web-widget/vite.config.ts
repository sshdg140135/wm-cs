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
  },
});