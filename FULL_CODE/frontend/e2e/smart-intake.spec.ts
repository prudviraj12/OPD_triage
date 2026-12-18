import { expect, test, type Page } from '@playwright/test'
import { fileURLToPath } from 'node:url'

// Smart intake in a real browser against the real API (disposable SQLite).
// OCR and voice tests run REAL local inference (Tesseract / faster-whisper); they need the
// optional intake dependencies installed (setup_intake.bat).
const fixture = (name: string) => fileURLToPath(new URL('./fixtures/' + name, import.meta.url))

async function login(page: Page) {
  await page.goto('/workspace')
  await page.getByRole('button', { name: 'Sign in as demo nurse' }).click()
  await expect(page.getByRole('heading', { name: 'Dashboard' })).toBeVisible()
}

test('nurse raises an emergency without any form, acknowledges it and completes an unidentified intake', async ({ page }) => {
  const errors: string[] = []
  page.on('pageerror', error => errors.push(error.message))
  await login(page)
  await page.getByRole('button', { name: 'Emergency', exact: true }).click()
  const dialog = page.getByRole('dialog')
  await dialog.getByText('Unconscious').click()
  await dialog.getByRole('button', { name: 'Send emergency alert' }).click()
  await expect(dialog.getByText(/Emergency request EMR-/)).toBeVisible()
  const reference = (await dialog.locator('strong').filter({ hasText: /^EMR-/ }).textContent())!
  await dialog.getByRole('button', { name: 'Close' }).click()
  const board = page.getByRole('region', { name: 'Emergency assistance requests' })
  await expect(board).toContainText('EMERGENCY ASSISTANCE REQUESTED · ' + reference)
  await board.getByRole('button', { name: 'Acknowledge' }).first().click()
  await expect(board).toContainText('Emergency request in progress · ' + reference)
  await board.getByRole('link', { name: 'Complete intake' }).first().click()
  await expect(page.getByRole('heading', { name: 'Emergency intake ' + reference })).toBeVisible()
  await page.getByRole('spinbutton', { name: /^Age/ }).fill('40')
  await page.getByRole('textbox', { name: 'Chief complaint' }).fill('Found unresponsive in waiting area')
  await page.getByRole('button', { name: 'Save and assess' }).click()
  await expect(page).toHaveURL(/\/visits\/\d+$/)
  await expect(page.getByRole('heading', { name: 'Unidentified ' + reference })).toBeVisible()
  expect(errors).toEqual([])
})

test('patient help request reaches the nurse board and the patient sees delivery only after a nurse screen loads it', async ({ page, browser }) => {
  await page.goto('/patient')
  await page.getByRole('button', { name: /I need help now/ }).click()
  await expect(page.getByText('Request saved. Waiting for the nurse station to receive it…')).toBeVisible()
  const nurse = await browser.newPage()
  let receipts = 0
  await nurse.route('**/api/emergency/requests/*/received', route => {
    receipts++
    return route.abort()
  })
  await login(nurse)
  await expect(nurse.getByRole('region', { name: 'Emergency assistance requests' })).toContainText('Patient asked for help')
  await expect.poll(() => receipts).toBeGreaterThan(0)
  const status = await page.request.get('/api/check-in/emergency')
  expect((await status.json()).request.staff_notified).toBe(false)
  await expect(page.getByText(/Request saved/)).toBeVisible()
  await nurse.unroute('**/api/emergency/requests/*/received')
  await expect(page.getByText('Nurses have received your request.')).toBeVisible({ timeout: 15000 })
  await page.reload()
  await expect(page.getByRole('button', { name: /I need help now/ })).toHaveCount(0)
  await nurse.close()
})

test('returning patient: identity must be verified before history is offered, then each item is applied only after acceptance', async ({ page }) => {
  await login(page)
  const name = 'E2E Returning ' + Date.now()
  await page.goto('/intake')
  await page.getByRole('textbox', { name: /Patient name/ }).fill(name)
  await page.getByLabel('Date of birth (optional)').fill('1980-04-12')
  await page.getByRole('spinbutton', { name: /^Age/ }).fill('45')
  await page.getByRole('textbox', { name: 'Existing conditions' }).fill('Asthma')
  await page.getByRole('button', { name: 'Save and assess' }).click()
  await expect(page).toHaveURL(/\/visits\/\d+$/)

  await page.goto('/intake')
  await page.getByRole('tab', { name: /Returning patient/ }).click()
  await page.getByRole('textbox', { name: 'Patient ID or name' }).fill(name)
  await page.locator('.result-list button').first().click()
  await expect(page.getByText(name)).toHaveCount(0) // name hidden before verification
  await page.getByLabel('Date of birth', { exact: true }).fill('1981-04-12')
  await page.getByRole('button', { name: 'Verify identity' }).click()
  await expect(page.getByText(/could not be verified|do not match|not match/i)).toBeVisible()
  await page.getByLabel('Date of birth', { exact: true }).fill('1980-04-12')
  await page.getByRole('button', { name: 'Verify identity' }).click()
  await expect(page.getByText(/Identity verified \(date of birth\)/)).toBeVisible()
  await page.getByRole('button', { name: 'Use this record' }).click()
  const panel = page.getByRole('region', { name: 'Check suggested details' })
  await expect(panel).toContainText('Asthma')
  await expect(page.getByRole('textbox', { name: 'Existing conditions' })).toHaveValue('')
  const conditions = panel.locator('li.extracted-field').filter({ hasText: 'Asthma' })
  await conditions.getByRole('button', { name: 'Accept' }).click()
  await panel.getByRole('button', { name: /Apply verified details/ }).click()
  await expect(page.getByRole('textbox', { name: 'Existing conditions' })).toHaveValue(/Asthma/)
  await expect(page.getByRole('textbox', { name: /Patient name/ })).toHaveValue(name)
  for (const label of ['Systolic', 'Oxygen']) {
    await expect(page.getByRole('spinbutton', { name: new RegExp(label) })).toHaveValue('')
  }
})

test('document scan (real OCR): original beside text, nothing applied until accepted', async ({ page }) => {
  test.setTimeout(90000)
  await login(page)
  await page.goto('/intake')
  await page.getByRole('tab', { name: /Scan document/ }).click()
  await page.getByText('The patient agrees to the document being scanned').click()
  await page.locator('input[type=file]').setInputFiles(fixture('prescription.png'))
  await page.getByRole('button', { name: 'Read document' }).click()
  const panel = page.getByRole('region', { name: 'Check suggested details' })
  await expect(panel).toBeVisible({ timeout: 60000 })
  await expect(page.getByRole('img', { name: /document/i }).first()).toBeVisible()
  await expect(page.getByRole('textbox', { name: 'Current medications' })).toHaveValue('')
  const medications = panel.locator('li.extracted-field').filter({ hasText: /Medications|medicines/i }).first()
  await medications.getByRole('button', { name: 'Accept' }).click()
  await panel.getByRole('button', { name: /Apply verified details/ }).click()
  await expect(page.getByRole('textbox', { name: 'Current medications' })).not.toHaveValue('')
})

test('a lost emergency response recovers the saved reference without another submission', async ({ page }) => {
  let posts = 0
  let reference = ''
  await page.route('**/api/check-in/emergency', async route => {
    if (route.request().method() !== 'POST') return route.continue()
    posts++
    const saved = await route.fetch()
    reference = (await saved.json()).request.reference
    await route.abort()
  })
  await page.goto('/patient')
  await page.getByRole('button', { name: /I need help now/ }).click()
  await expect(page.getByText(/Request saved/)).toBeVisible()
  await expect(page.locator('.help-status')).toContainText(reference)
  await expect(page.getByText(/Nurses have received/)).toHaveCount(0)
  expect(posts).toBe(1)
})

test('blocked patient session shows urgent fallback and no success', async ({ page }) => {
  await page.route('**/api/check-in/session', route => route.fulfill({ status: 204 }))
  await page.goto('/patient')
  await page.getByRole('button', { name: /I need help now/ }).click()
  await expect(page.getByRole('alert')).toContainText('call out for help NOW')
  await expect(page.getByText(/Request saved|Nurses have received/)).toHaveCount(0)
})
