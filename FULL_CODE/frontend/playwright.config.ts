import { defineConfig, devices } from '@playwright/test'
import { fileURLToPath } from 'node:url'

const backend = fileURLToPath(new URL('..', import.meta.url))
const python = process.platform === 'win32' ? '../.venv/Scripts/python.exe' : '../.venv/bin/python'
const baseURL = 'http://127.0.0.1:5174'
const external = process.env.OPD_E2E_EXTERNAL_URL

export default defineConfig({
  testDir: 'e2e',
  workers: 1,
  timeout: 45000,
  use: {
    ...devices['Desktop Chrome'],
    channel: process.env.OPD_PLAYWRIGHT_CHANNEL || 'chrome',
    baseURL: external || baseURL,
    screenshot: 'only-on-failure',
    trace: 'retain-on-failure',
  },
  webServer: external ? undefined : [
    { command: '"' + python + '" -m scripts.testing.e2e_api', cwd: backend, url: 'http://127.0.0.1:8001/api/health', timeout: 120000 },
    { command: 'npm run dev -- --port 5174 --strictPort', env: { OPD_API_PORT: '8001' }, url: baseURL, timeout: 45000 },
  ],
})
