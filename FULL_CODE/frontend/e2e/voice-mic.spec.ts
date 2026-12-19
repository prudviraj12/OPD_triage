import { expect, test, type Page } from '@playwright/test'
import { fileURLToPath } from 'node:url'

// Chrome's fake microphone plays a synthetic English recording; transcription is REAL (faster-whisper).
const fixture = (name: string) => fileURLToPath(new URL('./fixtures/' + name, import.meta.url))

async function login(page: Page) {
  await page.goto('/workspace')
  await page.getByRole('button', { name: 'Sign in as demo nurse' }).click()
  await expect(page.getByRole('heading', { name: 'Dashboard' })).toBeVisible()
}

test.use({ launchOptions: { args: ['--use-fake-ui-for-media-stream', '--use-fake-device-for-media-stream',
  '--use-file-for-fake-audio-capture=' + fixture('en_intake.wav')] } })

test('nurse records, reviews transcript and applies only accepted fields', async ({ page }) => {
  test.setTimeout(120000)
  const errors: string[] = []
  page.on('pageerror', error => errors.push(error.message))
  page.on('response', response => { if (response.status() >= 500) errors.push(response.url()) })
  page.on('console', message => {
    if (message.type() === 'error' && !message.text().includes('401')) errors.push(message.text())
  })
  await login(page)
  await page.goto('/intake')
  await page.getByRole('tab', { name: /Voice intake/ }).click()
  const start = page.getByRole('button', { name: 'Start recording' })
  await expect(start).toBeDisabled() // consent first
  await page.getByText('The patient agrees to voice recording').click()
  await page.getByRole('radio', { name: 'English' }).click()
  await start.click()
  await expect(page.getByText(/Recording 0:0/)).toBeVisible()
  await page.waitForTimeout(10500)
  await page.getByRole('button', { name: 'Stop' }).click()
  const panel = page.getByRole('region', { name: 'Check suggested details' })
  await expect(panel).toBeVisible({ timeout: 90000 })
  await expect(page.getByRole('textbox', { name: 'Check and correct the transcript' })).toHaveValue(/stomach pain/i)
  await expect(page.getByRole('spinbutton', { name: /^Age/ })).toHaveValue('')
  await panel.locator('li.extracted-field').filter({ hasText: /^Age/ }).getByRole('button', { name: 'Accept' }).click()
  await panel.getByRole('button', { name: /Apply verified details/ }).click()
  await expect(page.getByRole('spinbutton', { name: /^Age/ })).toHaveValue('45')
  const complaint = page.getByRole('textbox', { name: 'Chief complaint' })
  await expect(complaint).toHaveValue('')
  const name = 'Voice test ' + Date.now()
  await page.getByLabel('Patient name').fill(name)
  await complaint.fill('Stomach pain since yesterday')
  const assessed = page.waitForResponse(r => r.url().endsWith('/assess') && r.request().method() === 'POST')
  await page.getByRole('button', { name: 'Save and assess' }).click()
  expect((await assessed).status()).toBe(200)
  await expect(page.getByRole('heading', { name, exact: true })).toBeVisible()
  await expect(page.getByText('Suggested level and department')).toBeVisible()
  await page.getByRole('button', { name: 'Confirm triage' }).click()
  await page.getByRole('button', { name: 'Start consultation' }).click()
  await page.getByRole('button', { name: 'Finish visit' }).click()
  await page.getByRole('dialog').getByRole('button', { name: 'Complete visit' }).click()
  await expect(page.getByText('Completed', { exact: true })).toBeVisible()
  await page.reload()
  await expect(page.getByText('Completed', { exact: true })).toBeVisible()
  expect(errors).toEqual([])
})

test('camera captures a JPEG and withdrawing consent clears the staged upload', async ({ page }) => {
  await login(page)
  await page.goto('/intake')
  await page.getByRole('tab', { name: /Scan document/ }).click()
  const consent = page.getByText('The patient agrees to the document being scanned')
  await consent.click()
  await page.getByRole('button', { name: 'Use camera' }).click()
  await page.getByRole('button', { name: 'Capture photo' }).click()
  await expect(page.getByRole('img', { name: 'Selected document' })).toBeVisible()
  await consent.click()
  await expect(page.getByRole('button', { name: 'Read document' })).toHaveCount(0)
  await expect(page.getByRole('button', { name: 'Use camera' })).toBeDisabled()
})
