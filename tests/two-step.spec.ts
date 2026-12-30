import { expect, test } from '@playwright/test';
import { enlist, newEmail, problem, screenIsSound } from './help';
import { CODE, code, givePassword, turnOnTwoStep } from './hq-help';

test('new recovery codes replace the old ones', async ({ page }) => {
  const email = newEmail('new-codes');
  await enlist(page, email);
  const secret = await turnOnTwoStep(page);
  await page.getByRole('button', { name: 'Turn on' }).click();
  const shown = page.getByRole('listitem').filter({ hasText: CODE });
  const old = await shown.first().innerText();
  await page.getByRole('button', { name: 'I have saved them' }).click();
  await page.getByRole('button', { name: 'Get new recovery codes' }).click();
  await screenIsSound(page);
  await page.getByLabel('Security code').fill(code(secret, 1));
  await page.getByRole('button', { name: 'Replace them' }).click();
  await expect(shown).toHaveCount(10);
  const fresh = await shown.first().innerText();
  expect(fresh).not.toBe(old);
  await page.getByRole('button', { name: 'I have saved them' }).click();

  await page.getByRole('button', { name: /Sign off/ }).click();
  await givePassword(page, email);
  await page.getByLabel('Security code').fill(old);
  await page.getByRole('button', { name: /Finish signing in/ }).click();
  await expect(problem(page)).toContainText('That code is not right');
  await page.getByLabel('Security code').fill(fresh);
  await page.getByRole('button', { name: /Finish signing in/ }).click();
  await expect(page).toHaveURL('/home');
});

test('with two-step sign-in on, the password alone opens nothing', async ({ page }, info) => {
  const email = newEmail('two-step');
  await enlist(page, email);
  const secret = await turnOnTwoStep(page);
  await screenIsSound(page);
  await page.getByRole('button', { name: 'Turn on' }).click();
  await expect(page.getByRole('listitem').filter({ hasText: CODE })).toHaveCount(10);
  await screenIsSound(page);
  await page.screenshot({ path: info.outputPath('codes.png'), fullPage: true });
  await page.getByRole('button', { name: 'I have saved them' }).click();
  await expect(page.getByText('Two-step sign-in is on.')).toBeVisible();

  await page.getByRole('button', { name: /Sign off/ }).click();
  await givePassword(page, email);
  await expect(page.getByRole('heading', { name: 'Clearance check' })).toBeFocused();
  await screenIsSound(page);
  await page.screenshot({ path: info.outputPath('security-check.png') });
  await page.goto('/home');
  await expect(page).toHaveURL('/sign-in');

  await givePassword(page, email);
  await page.getByLabel('Security code').fill(code(secret, 1));
  await page.getByRole('button', { name: /Finish signing in/ }).click();
  await expect(page).toHaveURL('/home');
  await expect(page.getByRole('heading', { name: 'Commander Amina Mfano' })).toBeVisible();
});
