import { execFileSync } from 'node:child_process';
import { createHmac } from 'node:crypto';
import { expect, test } from '@playwright/test';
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

test('the owner opens HQ and sees every login; a researcher cannot', async ({ page }, info) => {
  test.skip(
    info.project.name !== 'desktop',
    'There can be only one owner. The phone size is checked here too.',
  );
  const email = newEmail('owner');
  await enlist(page, email, 'Test Owner');
  await page.goto('/admin');
  await expect(page.getByRole('heading', { name: 'Position not found' })).toBeVisible();

  execFileSync('uv', ['run', 'python', '-m', 'core.owner'], {
    cwd: 'api',
    env: { ...process.env, BRAINS_OWNER_EMAIL: email },
  });
  await page.reload();
  await expect(page.getByText('Turn on two-step sign-in in Barracks')).toBeVisible();
  await page.getByRole('main').getByRole('link').click();

  await page.getByLabel('Access code').fill(PASSWORD);
  await page.getByRole('button', { name: 'Turn on two-step sign-in' }).click();
  const secret = (await page.locator('p.font-mono').textContent()) ?? '';
  await screenIsSound(page);
  await page.getByLabel('Security code').fill(code(secret));
  await page.getByRole('button', { name: 'Turn on' }).click();
  await expect(page.getByRole('listitem').filter({ hasText: /^\w{5}-\w{5}$/ })).toHaveCount(10);
  await screenIsSound(page);
  await page.screenshot({ path: info.outputPath('codes.png'), fullPage: true });
  await page.getByRole('button', { name: 'I have saved them' }).click();
  await expect(page.getByText('Two-step sign-in is on.')).toBeVisible();

  await page.getByRole('link', { name: /HQ/ }).click();
  await expect(page.getByRole('row').filter({ hasText: email }).first()).toBeVisible();
  await screenIsSound(page);
  await page.screenshot({ path: info.outputPath('hq.png'), fullPage: true });
  await page.setViewportSize({ width: 360, height: 740 });
  await screenIsSound(page);
  await page.screenshot({ path: info.outputPath('hq-phone.png') });

  await page.getByRole('button', { name: /Sign off/ }).click();
  await page.getByLabel('Call sign').fill(email);
  await page.getByLabel('Access code').fill(PASSWORD);
  await page.getByRole('button', { name: 'Sign in' }).click();
  await page.getByRole('link', { name: /HQ/ }).click();
  await page.getByLabel('Security code').fill(code(secret, 1));
  await page.getByRole('button', { name: /Open HQ/ }).click();
  await expect(page.getByRole('heading', { name: 'Every login' })).toBeVisible();
});
