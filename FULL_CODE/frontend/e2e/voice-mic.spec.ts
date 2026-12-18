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
  const panel = page.getByRole('region', { name: 'Verify extracted details' })
  await expect(panel).toBeVisible({ timeout: 90000 })
  await expect(page.getByRole('textbox', { name: 'Check and correct the transcript' })).toHaveValue(/stomach pain/i)
  await expect(page.getByRole('spinbutton', { name: /^Age/ })).toHaveValue('')
  await panel.locator('li.extracted-field').filter({ hasText: /^Age/ }).getByRole('button', { name: 'Accept' }).click()
  await panel.getByRole('button', { name: /Apply verified details/ }).click()
  await expect(page.getByRole('spinbutton', { name: /^Age/ })).toHaveValue('45')
  await expect(page.getByRole('textbox', { name: 'Chief complaint' })).toHaveValue('') // not accepted → not applied
})
