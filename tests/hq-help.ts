import { execFileSync } from 'node:child_process';
import { createHmac } from 'node:crypto';
import { expect, type Page } from '@playwright/test';
import { enlist, newEmail, PASSWORD } from './help';

/** The code a phone app would show, worked out here from the standard (RFC 6238). */
export function code(secret: string, step = 0) {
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

export const CODE = /^\w{5}-\w{5}$/;

export async function turnOnTwoStep(page: Page) {
  await page.goto('/account');
  await page.getByLabel('Access code').fill(PASSWORD);
  await page.getByRole('button', { name: 'Turn on two-step sign-in' }).click();
  const secret = (await page.locator('p.font-mono').textContent()) ?? '';
  await page.getByLabel('Security code').fill(code(secret));
  return secret;
}

export async function givePassword(page: Page, email: string) {
  await page.getByLabel('Call sign').fill(email);
  await page.getByLabel('Access code').fill(PASSWORD);
  await page.getByRole('button', { name: 'Sign in' }).click();
}

export function sql(text: string) {
  const psql = ['psql', '-U', 'brains_owner', '-d', 'brains_browser_test', '-c', text];
  execFileSync('docker', ['compose', 'exec', '-T', 'postgres', ...psql], { windowsHide: true });
}

/** A new code. Without this each one would have to wait half a minute for the next. */
export function freshCode(secret: string) {
  sql('UPDATE users SET totp_last_step = NULL WHERE is_owner');
  return code(secret);
}

/** Joins, turns on two-step sign-in, and becomes the one owner of this test database. */
export async function becomeOwner(page: Page) {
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
    windowsHide: true,
  });
  await page.reload();
  return { email, secret, recovery };
}
