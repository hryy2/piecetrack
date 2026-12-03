import tailwindcss from '@tailwindcss/vite';
import react from '@vitejs/plugin-react';
import path from 'path';
import {defineConfig} from 'vite';

export default defineConfig(() => {
  return {
    plugins: [react(), tailwindcss()],
    resolve: {
      alias: {
        // __dirname 在 ESM 里是脚手架留下的,Vite 8 会就此发一条警告。
        '@': path.resolve(import.meta.dirname, '.'),
      },
    },
    server: {
      // DISABLE_HMR=true 时关掉热更新和文件监听(在很慢的机器上省 CPU)。
      hmr: process.env.DISABLE_HMR !== 'true',
      watch: process.env.DISABLE_HMR === 'true' ? null : {},
    },
  };
});
