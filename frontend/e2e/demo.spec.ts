import { expect, test } from '@playwright/test';

const shots = process.env.SHOTS_DIR;
const snap = async (page: import('@playwright/test').Page, name: string) => {
  if (shots) await page.screenshot({ path: `${shots}/${name}.png`, fullPage: true });
};

test.beforeEach(async ({ request }) => {
  expect((await request.post('/api/demo/reset')).ok()).toBeTruthy();
});

test('streetlight story: false resolution is caught, reopened and verified', async ({ page }) => {
  await page.goto('/');
  await expect(page.getByRole('heading', { name: /Good (morning|afternoon|evening)/ })).toBeVisible();
  await expect(page.locator('.intent-card')).toHaveCount(4);
  await snap(page, '01-home');

  await page.locator('a.intent-card[href="/intents/demo-streetlight"]').click();
  await page.getByRole('button', { name: 'Approve plan and complaint' }).click();
  await page.getByRole('button', { name: /File complaint with/ }).click();
  await expect(page.locator('.intent-head .badge').first()).toHaveText(/Acknowledged/i);

  // The authority closes it with a useless photo (driven from the director panel).
  await page.keyboard.press('Shift+D');
  await page.getByRole('button', { name: 'Mark resolved (bad photo)' }).click();
  await expect(page.getByText('Not proven ✗')).toBeVisible();
  await expect(page.locator('.verdict').first()).toContainText('underexposed');
  await page.getByRole('button', { name: 'Close director' }).click();
  await snap(page, '02-proof-says-no');

  await page.getByRole('button', { name: 'No, still broken' }).click();
  await page.getByRole('button', { name: 'Approve reopening request' }).click();
  await expect(page.getByRole('tab', { name: 'Reopening request' })).toBeVisible({ timeout: 30_000 });
  await page.getByRole('button', { name: 'Send reopening request' }).click();

  await page.keyboard.press('Shift+D');
  await page.getByRole('button', { name: 'Mark repaired (real fix)' }).click();
  await expect(page.getByText('Fixed ✓')).toBeVisible();
  await page.getByRole('button', { name: 'Close director' }).click();
  await page.getByRole('button', { name: "Yes, it's fixed" }).click();
  await expect(page.getByRole('heading', { name: 'Outcome verified' })).toBeVisible();
  await snap(page, '03-verified');

  await page.getByRole('link', { name: /shareable proof card/ }).click();
  await expect(page.locator('.proof-stamp')).toHaveText('VERIFIED');
  await expect(page.locator('.proof-headline')).toContainText('The evidence said otherwise');
  await snap(page, '04-proof-card');
});

test('capture: words become a reviewable plan', async ({ page }) => {
  await page.goto('/');
  await page.getByRole('button', { name: /Speak a new intention/ }).first().click();
  await page.getByLabel('Your intention').fill('There is a deep pothole near the school gate on 80 Feet Road for ten days. Photo attached.');
  await page.getByRole('button', { name: /Compile into a plan/ }).click();
  await expect(page.getByLabel('Title')).toHaveValue(/pothole/i);
  await expect(page.getByText(/Roads & Infrastructure/)).toBeVisible();
  await snap(page, '05-plan-review');
  await page.getByRole('button', { name: /Create intention/ }).click();
  await expect(page).toHaveURL(/\/intents\//);
  await expect(page.getByRole('button', { name: 'Approve plan and complaint' })).toBeVisible();
});

test('map and evidence pages render', async ({ page }) => {
  await page.goto('/map');
  await expect(page.locator('.map-pin')).toHaveCount(4);
  await page.goto('/evidence');
  await expect(page.locator('.evidence-tile').first()).toBeVisible();
});
