import { expect, test } from '@playwright/test';
import { enlist, linkFor, newEmail, PASSWORD, problem, screenIsSound } from './help';

test('join, launch an operation, sign off and come back', async ({ page }, info) => {
  const email = newEmail('join');
  await enlist(page, email);
  await screenIsSound(page);
  await page.screenshot({ path: info.outputPath('home-empty.png'), fullPage: true });

  await page.getByRole('link', { name: /I have a document/ }).click();
  await expect(page.getByLabel('Chapter One, introduction')).toBeChecked();
  await page.getByRole('button', { name: 'Create project' }).click();
  await expect(problem(page)).toBeFocused();
  await page.getByRole('link', { name: 'Give the operation a title' }).click();
  await expect(page.getByLabel('Working title')).toBeFocused();
  await screenIsSound(page);
  await page.screenshot({ path: info.outputPath('launch.png'), fullPage: true });
  await page.getByLabel('Working title').fill('Water access in Dodoma');
  await page.getByRole('button', { name: 'Create project' }).click();
  await expect(page.getByRole('heading', { name: 'Water access in Dodoma' })).toBeVisible();
  await screenIsSound(page);
  await page.screenshot({ path: info.outputPath('briefing.png'), fullPage: true });

  await page.getByRole('link', { name: 'All operations' }).click();
  await expect(page.getByRole('link', { name: /Water access in Dodoma/ })).toBeVisible();
  await expect(page.getByRole('link', { name: /HQ/ })).toHaveCount(0);
  await screenIsSound(page);
  await page.screenshot({ path: info.outputPath('home.png'), fullPage: true });

  await page.getByRole('button', { name: /Sign off/ }).click();
  await expect(page).toHaveURL('/sign-in');
  await page.goto('/home');
  await expect(page).toHaveURL('/sign-in');

  await page.getByLabel('Call sign').fill(email);
  await page.getByLabel('Access code').fill('not my password');
  await page.keyboard.press('Enter');
  await expect(problem(page)).toContainText('The email or password is not right');
  await screenIsSound(page);
  await page.screenshot({ path: info.outputPath('sign-in-wrong.png'), fullPage: true });
  await page.getByLabel('Access code').fill(PASSWORD);
  await page.keyboard.press('Enter');
  await expect(page.getByRole('link', { name: /Water access in Dodoma/ })).toBeVisible();
});

test('reset a password', async ({ page }) => {
  const email = newEmail('reset');
  await enlist(page, email);
  await page.context().clearCookies();
  await page.goto('/sign-in');
  await page.getByRole('link', { name: 'Reset password' }).click();
  await expect(page.getByRole('heading', { name: 'New access code' })).toBeVisible();
  await page.getByLabel('Call sign').fill(email);
  await page.getByRole('button', { name: 'Email me a link' }).click();
  await expect(page.getByRole('status')).toContainText('a link is on its way');
  await page.goto(await linkFor(page, email, 'password'));
  await expect(page.getByLabel('New access code')).toBeVisible();
  expect(new URL(page.url()).hash, 'The secret must leave the address bar').toBe('');
  await page.getByLabel('New access code').fill('password123');
  await page.getByRole('button', { name: 'Save new password' }).click();
  await expect(problem(page)).toContainText('easy to guess');
  await page.getByLabel('New access code').fill('mvua-kubwa-dodoma');
  await page.getByRole('button', { name: 'Save new password' }).click();
  await expect(page.getByRole('status')).toContainText('Your new password is saved');
});

test('the whole sign-in works by keyboard', async ({ page }) => {
  await page.goto('/sign-in');
  await screenIsSound(page);
  await page.getByLabel('Call sign').focus();
  await page.keyboard.press('Tab');
  await expect(page.getByLabel('Access code')).toBeFocused();
  await page.keyboard.type('abc');
  await page.keyboard.press('Tab');
  await page.keyboard.press('Enter');
  await expect(page.getByLabel('Access code')).toHaveAttribute('type', 'text');
  await page.keyboard.press('Tab');
  await page.keyboard.press('Enter');
  await expect(problem(page)).toBeFocused();
});

test('a lost connection is explained and nothing typed is lost', async ({ page, context }) => {
  await page.goto('/sign-in');
  await page.getByLabel('Call sign').fill('amina@example.com');
  await page.getByLabel('Access code').fill(PASSWORD);
  await context.setOffline(true);
  await page.getByRole('button', { name: 'Sign in' }).click();
  await expect(problem(page)).toContainText('No connection');
  await expect(page.getByLabel('Call sign')).toHaveValue('amina@example.com');
});

for (const path of ['/sign-up', '/reset-password', '/confirm-email', '/nowhere']) {
  test(`${path} is sound`, async ({ page }) => {
    const scripts: string[] = [];
    page.on(
      'console',
      (m) => m.text().includes('Content Security Policy') && scripts.push(m.text()),
    );
    await page.goto(path);
    await screenIsSound(page);
    expect(scripts).toEqual([]);
  });
}
