import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';
export default defineConfig({ plugins: [react()], build: { rollupOptions: { output: { manualChunks(id) { if (id.replaceAll('\\','/').includes('/catalog-source/')) return 'source-catalog'; } } } }, server: { port: 5173, strictPort: true, proxy: { '/api': 'http://127.0.0.1:8000', '/assets': 'http://127.0.0.1:8000', '/ws': { target: 'ws://127.0.0.1:8000', ws: true } } } });
