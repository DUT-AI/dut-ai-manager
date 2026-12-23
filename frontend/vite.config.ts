import { defineConfig, loadEnv } from 'vite'
import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'
import path from 'path'

// https://vite.dev/config/
export default defineConfig(({ mode }) => {
  const envDir = path.resolve(__dirname, '..')
  const env = loadEnv(mode, envDir, '')
  const proxyTarget = env.VITE_PROXY_TARGET || 'http://localhost:8001'

  return {
    plugins: [
      react(),
      tailwindcss(),
    ],
    envDir: '../',  // Load .env / .env.dev / .env.prod from root directory
    resolve: {
      alias: {
        '@': path.resolve(__dirname, './src'),
      },
    },
    server: {
      allowedHosts: ['test.phuocnguyn.id.vn'],
      proxy: {
        '/api': {
          target: proxyTarget,
          changeOrigin: true,
        },
      },
    },
  }
})
