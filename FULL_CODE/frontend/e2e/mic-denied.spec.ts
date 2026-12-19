import { expect, test, type Page } from '@playwright/test'


async function login(page: Page) {
  await page.goto('/workspace')
  await page.getByRole('button', { name: 'Sign in as demo nurse' }).click()
  await expect(page.getByRole('heading', { name: 'Dashboard' })).toBeVisible()
}

test.use({ launchOptions: { args: ['--deny-permission-prompts'] } })

test('shows a clear message and manual entry keeps working', async ({ page }) => {
  await login(page)
  await page.goto('/intake')
  await page.getByRole('tab', { name: /Voice intake/ }).click()
  await page.getByText('The patient agrees to voice recording').click()
  await page.getByRole('button', { name: 'Start recording' }).click()
  await expect(page.getByRole('alert').filter({ hasText: /type the details/i })).toBeVisible()
  await page.getByRole('tab', { name: /Manual entry/ }).click()
  await page.getByRole('textbox', { name: 'Chief complaint' }).fill('Headache')
  await expect(page.getByRole('textbox', { name: 'Chief complaint' })).toHaveValue('Headache')
})

test('camera denial leaves file selection available', async ({ page }) => {
  await login(page)
  await page.goto('/intake')
  await page.getByRole('tab', { name: /Scan document/ }).click()
  await page.getByText('The patient agrees to the document being scanned').click()
  await page.getByRole('button', { name: 'Use camera' }).click()
  await expect(page.locator('.camera-capture [role=status]')).toContainText(/camera/i)
  await page.getByRole('button', { name: 'Close camera' }).click()
  await expect(page.locator('input[type=file]')).toBeEnabled()
})
