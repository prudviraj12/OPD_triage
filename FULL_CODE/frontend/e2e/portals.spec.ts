import { test, expect } from '@playwright/test'

test('a patient checks in, refreshes their receipt and clears it on a shared device', async ({
  page,
  browser,
}) => {
  const assets: string[] = []
  page.on('request', (r) => assets.push(r.url()))
  await page.goto('/patient')
  await page.getByLabel('Name', { exact: true }).fill('Fictional portal arrival')
  await page.getByLabel('Age in years').fill('36')
  await page.getByLabel('What brings you in today?').fill('I have a sore throat.')
  await page.getByRole('button', { name: 'Check in', exact: true }).click()
  await expect(page.locator('.receipt h2')).toHaveText(/OPD-\d+/)
  const token = await page.locator('.receipt h2').innerText()
  await page.reload()
  await expect(page.locator('.receipt h2')).toHaveText(token)
  const other = await browser.newPage()
  try {
    await other.goto(new URL('/patient', page.url()).href)
    await expect(other.getByLabel('Age in years')).toBeVisible()
  } finally {
    await other.close()
  }
  await page.getByRole('button', { name: 'Clear visit from this browser' }).click()
  await expect(page.getByLabel('Age in years')).toBeVisible()
  expect(assets.filter((url) => /heart\.glb|HeartScene|CareAtlas/.test(url))).toEqual([])
})
test('management opens aggregate operations and evaluation directly', async ({ page }) => {
  await page.goto('/management')
  await page.getByRole('button', { name: 'Sign in as demo manager' }).click()
  await expect(page.getByRole('heading', { name: 'Hospital operations' })).toBeVisible()
  await expect(page.getByRole('heading', { name: 'Current queue' })).toBeVisible()
  await page.getByRole('combobox', { name: 'Period' }).selectOption('14')
  await page.getByRole('link', { name: 'Model evaluation' }).click()
  await expect(page.getByRole('heading', { name: 'Model evaluation' })).toBeVisible()
  await page.goto('/queue')
  await expect(page).toHaveURL(/\/management$/)
})
