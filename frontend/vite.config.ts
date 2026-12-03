import react from '@vitejs/plugin-react';
import { defineConfig } from 'vite';

const scenes = new URL('../shared/scenes/', import.meta.url).pathname.replace(/^\/(?=[A-Za-z]:)/, '');

export default defineConfig({
  base: './',
  plugins: [react()],
  resolve: { alias: { '@scenes': decodeURIComponent(scenes) } },
  server: {
    fs: { allow: ['.', decodeURIComponent(scenes)] },
    proxy: { '/api': 'http://127.0.0.1:8000' },
  },
  build: {
    rolldownOptions: {
      output: {
        codeSplitting: {
          groups: [
            { name: 'three-core', test: /node_modules[\\/]three[\\/].*three\.core/ },
            { name: 'three-renderer', test: /node_modules[\\/]three/ },
          ],
        },
      },
    },
  },
});
