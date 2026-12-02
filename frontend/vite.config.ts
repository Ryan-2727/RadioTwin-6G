import react from '@vitejs/plugin-react';
import { defineConfig } from 'vite';

export default defineConfig({
  base: './',
  plugins: [react()],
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
