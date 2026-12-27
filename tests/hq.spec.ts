import { execFileSync } from 'node:child_process';
import { createHmac } from 'node:crypto';
import { expect, type Page, test } from '@playwright/test';
import { enlist, newEmail, PASSWORD, screenIsSound } from './help';

/** The code a phone app would show, worked out here from the standard (RFC 6238). */
function code(secret: string, step = 0) {
  const bits = [...secret]
    .map((c) => 'ABCDEFGHIJKLMNOPQRSTUVWXYZ234567'.indexOf(c).toString(2).padStart(5, '0'))
    .join('');
  const key = Buffer.from((bits.match(/.{8}/g) ?? []).map((b) => Number.parseInt(b, 2)));
  const time = Buffer.alloc(8);
  time.writeBigUInt64BE(BigInt(Math.floor(Date.now() / 30_000) + step));
  const hash = createHmac('sha1', key).update(time).digest();
  const at = (hash[19] ?? 0) & 15;
  return String((hash.readUInt32BE(at) & 0x7fffffff) % 1_000_000).padStart(6, '0');
}

const CODE = /^\w{5}-\w{5}$/;

async function turnOnTwoStep(page: Page) {
  await page.goto('/account');
  await page.getByLabel('Access code').fill(PASSWORD);
  await page.getByRole('button', { name: 'Turn on two-step sign-in' }).click();
  const secret = (await page.locator('p.font-mono').textContent()) ?? '';
  await page.getByLabel('Security code').fill(code(secret));
  return secret;
}

async function givePassword(page: Page, email: string) {
  await page.getByLabel('Call sign').fill(email);
  await page.getByLabel('Access code').fill(PASSWORD);
  await page.getByRole('button', { name: 'Sign in' }).click();
}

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
  await expect(page.getByRole('heading', { name: 'Security check' })).toBeFocused();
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

test('the owner opens HQ and sees every login; a researcher cannot', async ({ page }, info) => {
  test.skip(
    info.project.name !== 'desktop',
    'There can be only one owner. The phone size is checked here too.',
  );
  const email = newEmail('owner');
  await enlist(page, email, 'Test Owner');
  await page.goto('/admin');
  await expect(page.getByRole('heading', { name: 'Position not found' })).toBeVisible();
  const secret = await turnOnTwoStep(page);
  await page.getByRole('button', { name: 'Turn on' }).click();
  const recovery = await page.getByRole('listitem').filter({ hasText: CODE }).first().innerText();
  await page.getByRole('button', { name: 'I have saved them' }).click();
  await expect(page.getByText('Two-step sign-in is on.')).toBeVisible();

  execFileSync('uv', ['run', 'python', '-m', 'core.owner'], {
    cwd: 'api',
    env: { ...process.env, BRAINS_OWNER_EMAIL: email },
  });
  await page.reload();
  await page.getByRole('link', { name: /HQ/ }).click();
  await expect(page.getByRole('row').filter({ hasText: email }).first()).toBeVisible();
  await screenIsSound(page);
  await page.screenshot({ path: info.outputPath('hq.png'), fullPage: true });
  await page.setViewportSize({ width: 360, height: 740 });
  await screenIsSound(page);
  await page.screenshot({ path: info.outputPath('hq-phone.png') });

  await page.getByRole('button', { name: /Sign off/ }).click();
  await givePassword(page, email);
  await page.getByLabel('Security code').fill(code(secret, 1));
  await page.getByRole('button', { name: /Finish signing in/ }).click();
  await page.getByRole('link', { name: /HQ/ }).click();
  await expect(page.getByRole('heading', { name: 'Every login' })).toBeVisible();

  // Half an hour later HQ closes again.
  const sql = "UPDATE sessions SET two_step_at = two_step_at - interval '31 minutes'";
  const psql = ['psql', '-U', 'brains_owner', '-d', 'brains_browser_test', '-c', sql];
  execFileSync('docker', ['compose', 'exec', '-T', 'postgres', ...psql]);
  await page.reload();
  await page.getByLabel('Security code').fill(recovery);
  await page.getByRole('button', { name: /Open HQ/ }).click();
  await expect(page.getByRole('heading', { name: 'Every login' })).toBeVisible();
});
