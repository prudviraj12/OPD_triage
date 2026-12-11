import { expect, test } from '@playwright/test'

test('public overview works without a staff session and launches the protected dashboard', async ({
  page,
}) => {
  const requests: string[] = []
  page.on('request', (request) => requests.push(request.url()))
  await page.goto('/')
  await expect(page.getByRole('heading', { level: 1 })).toContainText('Every second')
  await page.getByRole('link', { name: 'How it works', exact: true }).click()
  await expect(page.locator('#how-it-works')).toBeInViewport()
  await page.getByRole('button', { name: 'हिन्दी' }).click()
  await expect(page.locator('#language blockquote')).toHaveAttribute('lang', 'hi')
  await page.getByRole('button', { name: 'Confirm example review' }).click()
  await expect(page.getByRole('button', { name: 'Example reviewed' })).toBeDisabled()
  await page.getByRole('button', { name: 'L4', exact: true }).click()
  await expect(page.locator('#safety .aside-note')).toContainText('Less urgent')
  await page.getByText('Compare queue ordering').click()
  await page.getByRole('button', { name: 'Arrival order' }).click()
  await expect(page.locator('#hospital ol li').first()).toContainText('Patient A')
  await page.getByRole('button', { name: 'Clinical priority' }).click()
  await expect(page.locator('#hospital ol li').first()).toContainText('Patient B')
  await page.getByText('Preview the nurse workspace').click()
  for (const tab of await page.locator('#hospital details').nth(1).getByRole('button').all()) {
    await tab.click()
    await expect
      .poll(() =>
        page.locator('#hospital details img').evaluate((img) => (img as HTMLImageElement).naturalWidth),
      )
      .toBeGreaterThan(0)
  }
  expect(requests.some((url) => url.includes('/api/'))).toBe(false)
  await page.getByRole('link', { name: 'Launch workspace' }).first().click()
  await expect(page).toHaveURL(/\/login$/)
  await page.getByRole('button', { name: 'Sign in as demo nurse' }).click()
  await expect(page).toHaveURL(/\/workspace$/)
  await page.goto('/')
  await expect(page.getByRole('heading', { level: 1 })).toContainText('Every second')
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
  await expect(page.locator('.queue-table .patient-name')).toHaveText(
    queue.items.map((row: { name: string }) => row.name),
  )
  expect(
    requests.filter((url) =>
      /HeartScene|heart.glb|anatomy.webp|CareAtlas|\/previews\/|\/Landing[.-]/i.test(url),
    ),
  ).toEqual([])
})

test('mobile navigation and reduced motion', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 })
  await page.emulateMedia({ reducedMotion: 'reduce' })
  await page.goto('/')
  await expect(page.locator('.heart-still')).toBeVisible()
  await expect(page.locator('.heart-render canvas')).toBeHidden()
  await page.getByRole('button', { name: 'Open menu' }).click()
  await page.getByRole('navigation').getByRole('link', { name: 'How it works' }).click()
  await expect(page.locator('#how-it-works')).toBeInViewport()
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(390)
})

test('the story stays usable when the heart model cannot load', async ({ page }) => {
  await page.route('**/heart.glb', route => route.abort())
  await page.goto('/')
  await expect(page.locator('.heart-still')).toBeVisible()
  await page.getByRole('link', {name: 'Skip experience', exact: true}).last().click()
  await expect(page.locator('#paths')).toBeInViewport()
  await page.locator('#paths').getByRole('link', {name: /Patient/}).click()
  await expect(page.getByRole('heading', {name: 'Patient check-in'})).toBeVisible()
})

