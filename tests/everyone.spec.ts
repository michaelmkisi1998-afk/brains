import { expect, test } from '@playwright/test';
import { problem, screenIsSound } from './help';

const TIP =
  /Already have a proposal|Save a version|Start anywhere|Choose your university|Check your exported/;

test('tips pass on the gate, and the privacy notice says who can see what', async ({
  page,
  context,
}, info) => {
  await page.goto('/sign-in');
  const tips = page.getByRole('complementary', { name: 'Tips' });
  await expect(tips).toContainText(TIP);
  // Only on demand: nothing around it is announced when it changes.
  expect(await tips.evaluate((e) => !!e.closest('[aria-live], [role=status]'))).toBe(false);
  await tips.getByRole('button', { name: 'Pause tips' }).click();
  const before = await tips.locator('p').textContent();
  await tips.getByRole('button', { name: 'Next tip' }).click();
  await expect(tips.locator('p')).not.toHaveText(before ?? '');
  await tips.getByRole('button', { name: 'Previous tip' }).click();
  await expect(tips.locator('p')).toHaveText(before ?? '');
  await screenIsSound(page);
  await page.screenshot({ path: info.outputPath('sign-in.png'), fullPage: true });

  await page.goto('/sign-up');
  await expect(tips).toContainText(TIP);
  await expect(page.locator('body')).not.toContainText(/owner|can see|who runs/i);
  await screenIsSound(page);
  await page.screenshot({ path: info.outputPath('sign-up.png'), fullPage: true });
  await page.getByLabel('Your name').fill('Amina');
  const opened = context.waitForEvent('page');
  await page.getByRole('link', { name: /Privacy notice.*new tab/ }).click();
  const notice = await opened;
  await expect(notice.getByRole('heading', { name: 'Privacy notice' })).toBeVisible();
  await expect(notice.getByText('The owner of BRAINS can open and read any project')).toBeVisible();
  await expect(notice.getByText('Each time someone signs in, or tries to')).toBeVisible();
  await expect(notice.getByText('remembers this device for 400 days')).toBeVisible();
  await screenIsSound(notice);
  await notice.screenshot({ path: info.outputPath('privacy.png'), fullPage: true });
  await expect(page.getByLabel('Your name')).toHaveValue('Amina');
});

test('signing in never waits for tips, and loading shows those that are kept', async ({
  page,
}, info) => {
  await page.goto('/sign-in');
  await expect(page.getByRole('complementary', { name: 'Tips' })).toContainText(TIP);
  let go = () => {};
  const held = new Promise<void>((done) => {
    go = done;
  });
  await page.route('**/api/v1/notices', async (route) => {
    await held;
    await route.abort();
  });
  await page.reload();
  await expect(page.getByLabel('Call sign')).toBeEditable();
  const place = await page.getByLabel('Call sign').boundingBox();
  await page.getByLabel('Call sign').fill('nobody@example.com');
  await page.getByLabel('Access code').fill('not my password');
  await page.getByRole('button', { name: 'Sign in' }).click();
  await expect(page.getByText('The email or password is not right')).toBeVisible();
  expect(place).toBeTruthy();

  // A slow connection: the first page after the gate is still on its way.
  await page.route('**/api/v1/me', async (route) => {
    await held;
    await route.abort();
  });
  await page.goto('/home');
  await expect(page.getByRole('complementary', { name: 'Tips' })).toContainText(TIP);
  await page.screenshot({ path: info.outputPath('loading.png') });
  go();
  await page.unrouteAll({ behavior: 'wait' });
});

test('clicks sound, and one switch turns every sound off and is remembered', async ({ page }) => {
  await page.addInitScript(() => {
    const start = AudioScheduledSourceNode.prototype.start;
    AudioScheduledSourceNode.prototype.start = function (...when) {
      document.documentElement.dataset.sounds = String(sounds() + 1);
      return start.apply(this, when);
    };
    const sounds = () => Number(document.documentElement.dataset.sounds ?? 0);
  });
  const sounds = () => page.evaluate(() => Number(document.documentElement.dataset.sounds ?? 0));
  const speaker = page.getByRole('switch', { name: 'Sound' });
  await page.goto('/sign-in');
  await expect(speaker).toBeChecked();
  expect(await sounds()).toBe(0);
  await page.getByLabel('Call sign').fill('amina@example.com');
  await page.keyboard.type('x');
  expect(await sounds(), 'typing is silent').toBe(0);
  await page.getByRole('button', { name: 'Sign in' }).click();
  await expect(problem(page)).toBeFocused();
  const heard = await sounds();
  expect(heard).toBeGreaterThan(0);

  await speaker.click();
  await expect(speaker).not.toBeChecked();
  await page.reload();
  await expect(speaker).not.toBeChecked();
  await page.getByRole('button', { name: 'Sign in' }).click();
  await expect(problem(page)).toBeFocused();
  expect(await sounds()).toBe(0);
  await speaker.click();
  await expect(speaker).toBeChecked();
  expect(await sounds()).toBeGreaterThan(0);
  await screenIsSound(page);
});
