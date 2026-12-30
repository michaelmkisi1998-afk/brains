import { expect, test } from '@playwright/test';
import { enlist, newEmail, screenIsSound } from './help';
import { CODE, code, givePassword, turnOnTwoStep } from './hq-help';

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
