import { defineConfig, devices } from '@playwright/test'
import { fileURLToPath } from 'node:url'
import { randomBytes } from 'node:crypto'

const backend = fileURLToPath(new URL('..', import.meta.url))
const python = process.platform === 'win32' ? '../.venv/Scripts/python.exe' : '../.venv/bin/python'
const baseURL = 'http://127.0.0.1:5174'
const external = process.env.OPD_E2E_EXTERNAL_URL
// A fresh demo password for every test run; it is never written to the repository.
const demoPassword = process.env.OPD_DEMO_PASSWORD || (process.env.OPD_DEMO_PASSWORD = randomBytes(18).toString('base64url'))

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
    { command: '"' + python + '" -m scripts.testing.e2e_api', cwd: backend, env: { OPD_DEMO_PASSWORD: demoPassword }, url: 'http://127.0.0.1:8001/api/health', timeout: 120000 },
    { command: 'npm run dev -- --port 5174 --strictPort', env: { OPD_API_PORT: '8001', VITE_OPD_DEMO_PASSWORD: demoPassword }, url: baseURL, timeout: 45000 },
  ],
})
