import tailwindcss from '@tailwindcss/vite'
import react from '@vitejs/plugin-react'
import { fileURLToPath } from 'node:url'
import { loadEnv } from 'vite'
import { defineConfig } from 'vitest/config'

export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, fileURLToPath(new URL('../..', import.meta.url)), 'OPD_')
  const proxy = { '/api': { target: 'http://127.0.0.1:' + (process.env.OPD_API_PORT ?? env.OPD_API_PORT ?? '8000') } }
  return {
    plugins: [react(), tailwindcss()],
    server: { host: '127.0.0.1', strictPort: true, proxy },
    preview: { host: '127.0.0.1', proxy },
    test: { include: ['src/**/*.test.{ts,tsx}'], environment: 'jsdom' },
  }
})
