import { expect, test } from '@playwright/test'

test('public overview works without a staff session and launches the protected dashboard', async ({
  page,
}) => {
  const requests: string[] = []
  page.on('request', (request) => requests.push(request.url()))
  await page.goto('/')
  await expect(page.getByRole('heading', { level: 1 })).toContainText('frontline')
  for (const label of ['Technology', 'How it works', 'Safety', 'Overview']) {
    const link = page.getByRole('navigation').getByRole('link', { name: label, exact: true })
    await link.click()
    await expect(page.locator((await link.getAttribute('href')) as string)).toBeInViewport()
  }
  await page.getByRole('button', { name: 'Arrival order' }).click()
  await expect(page.locator('.queue-demo li').first()).toContainText('Patient A')
  await page.getByRole('button', { name: 'Clinical priority' }).click()
  await expect(page.locator('.queue-demo li').first()).toContainText('Patient B')
  await page.getByRole('button', { name: 'हिन्दी' }).click()
  await expect(page.locator('.language-demo blockquote')).toHaveAttribute('lang', 'hi')
  await page.getByRole('button', { name: 'Confirm example symptoms' }).click()
  await expect(page.getByRole('button', { name: 'Symptoms confirmed in this example' })).toBeDisabled()
  await page.getByRole('button', { name: 'Level 4' }).click()
  await expect(page.locator('.level-detail')).toContainText('Less Urgent')
  for (const tab of await page.locator('.preview-tabs button').all()) {
    await tab.click()
    await expect
      .poll(() =>
        page.locator('.preview-section img').evaluate((img) => (img as HTMLImageElement).naturalWidth),
      )
      .toBeGreaterThan(0)
  }
  expect(requests.some((url) => url.includes('/api/'))).toBe(false)
  await page.getByRole('link', { name: 'Launch clinical workspace' }).first().click()
  await expect(page).toHaveURL(/\/login$/)
  await page.getByRole('button', { name: 'Sign in as demo nurse' }).click()
  await expect(page).toHaveURL(/\/workspace$/)
  await page.goto('/')
  await expect(page.getByRole('heading', { level: 1 })).toContainText('frontline')
})

test('protected deep links survive sign in and load only workspace resources', async ({ page }) => {
  const requests: string[] = []
  page.on('request', (request) => requests.push(request.url()))
  await page.goto('/queue')
  await page.getByRole('button', { name: 'Sign in as demo nurse' }).click()
  await expect(page).toHaveURL(/\/queue$/)
  await expect(page.getByRole('heading', { name: 'Patient queue' })).toBeVisible()
  await page.setViewportSize({ width: 800, height: 880 })
  await expect(page.locator('.queue-table tbody tr').first()).toBeVisible()
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(800)
  const queue = await (await page.request.get('/api/queue?scope=waiting&sort=priority&limit=25')).json()
  await expect(page.locator('.queue-table .patient-name')).toHaveText(queue.items.map((row: {name:string}) => row.name))
  expect(
    requests.filter((url) => /HeartScene|cardiac-study|\/previews\/|\/Landing[.-]/i.test(url)),
  ).toEqual([])
})

test('mobile navigation and reduced motion', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 })
  await page.emulateMedia({ reducedMotion: 'reduce' })
  await page.goto('/')
  await expect(page.locator('.heart-still')).toBeVisible()
  await expect(page.locator('.heart canvas')).toBeHidden()
  await page.getByRole('button', { name: 'Open menu' }).click()
  await page.getByRole('navigation').getByRole('link', { name: 'Safety' }).click()
  await expect(page.locator('#safety')).toBeInViewport()
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(390)
})
