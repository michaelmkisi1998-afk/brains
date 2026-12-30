import { randomUUID } from 'node:crypto';
import AxeBuilder from '@axe-core/playwright';
import { expect, type Page } from '@playwright/test';

export const PASSWORD = 'maji-safi-kijijini';
export const newEmail = (name: string) => `${name}-${randomUUID().slice(0, 8)}@example.com`;

/** The error box. Next.js adds an alert of its own, which is not one. */
export const problem = (page: Page) => page.locator('[role=alert]:not(#__next-route-announcer__)');

const INBOX = 'http://127.0.0.1:58025/api/v1';

/** The path and secret in the newest email to this address whose subject holds these words. */
export async function linkFor(page: Page, email: string, subject: string): Promise<string> {
  let link = '';
  await expect(async () => {
    const query = encodeURIComponent(`to:"${email}" subject:"${subject}"`);
    const list = await (await page.request.get(`${INBOX}/search?query=${query}`)).json();
    const mail = await (await page.request.get(`${INBOX}/message/${list.messages[0].ID}`)).json();
    link = /http:\/\/localhost:3001(\/\S+#\S+)/.exec(mail.Text)?.[1] ?? '';
    expect(link).not.toBe('');
  }).toPass({ timeout: 20_000 });
  return link;
}

export async function enlist(page: Page, email: string, name = 'Amina Mfano') {
  await page.goto('/sign-up');
  await page.getByLabel('Your name').fill(name);
  await page.getByLabel('Call sign').fill(email);
  await page.getByLabel('New access code').fill(PASSWORD);
  await page.getByRole('button', { name: 'Create account' }).click();
  await expect(page.getByRole('heading', { name: 'Check your comms' })).toBeVisible();
  await page.goto(await linkFor(page, email, 'Confirm'));
  await page.getByLabel('Access code').fill(PASSWORD);
  await page.getByRole('button', { name: 'Confirm and sign in' }).click();
  await expect(page.getByRole('heading', { name: `Commander ${name}` })).toBeVisible();
}

/** Rules for every screen: readable by everyone, and never scrolls sideways, even with big text. */
export async function screenIsSound(page: Page) {
  // Colours are measured at rest. A tip that is just fading in has another one for a moment.
  await page.emulateMedia({ reducedMotion: 'reduce' });
  const found = await new AxeBuilder({ page })
    .withTags(['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa'])
    .disableRules('target-size')
    .analyze();
  // Sizes are measured with the whole page in view. Else a button that is just scrolling
  // under the bar at the bottom of a phone counts as a small one. Twice the height, because
  // some parts of the page grow with the window.
  const size = page.viewportSize();
  const height = await page.evaluate(() => document.documentElement.scrollHeight);
  if (size) await page.setViewportSize({ ...size, height: 2 * height });
  const small = await new AxeBuilder({ page }).withRules('target-size').analyze();
  if (size) await page.setViewportSize(size);
  await page.emulateMedia({ reducedMotion: null });
  const wrong = [...found.violations, ...small.violations];
  expect(wrong.map((v) => `${v.id}: ${v.nodes[0]?.target}`)).toEqual([]);
  const tooWide = () =>
    page.evaluate(
      () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
    );
  expect(await tooWide(), 'scrolls sideways').toBe(0);
  const style = await page.addStyleTag({
    content:
      'html { font-size: 200% !important } * { font-family: Verdana, sans-serif !important }',
  });
  expect(await tooWide(), 'scrolls sideways with big, wide text').toBe(0);
  await style.evaluate((e) => e.parentNode?.removeChild(e));
  await expect(page.locator('h1')).toHaveCount(1);
}

const ORIGIN = { origin: 'http://localhost:3001' };

/** Asks the API as the person who is signed in on this page. */
export async function api(
  page: Page,
  method: 'GET' | 'POST' | 'PUT',
  path: string,
  data?: unknown,
  version?: number,
) {
  const headers = version ? { ...ORIGIN, 'if-match': String(version) } : ORIGIN;
  const got = await page.request.fetch(`/api/v1/projects${path}`, { method, headers, data });
  expect(got.ok(), `${method} ${path}: ${got.status()} ${await got.text()}`).toBe(true);
  return got.json();
}

export async function newProject(page: Page, title = 'Water access in Dodoma'): Promise<string> {
  const body = { title, starting_point: 'chapter_1', language: 'en' };
  return (await api(page, 'POST', '', body)).id;
}

/** A document with these sections, made without an upload. Gives its place in the API. */
export async function newDocument(page: Page, project: string, ...headings: string[]) {
  const body = { kind: 'proposal', title: 'My proposal' };
  const { id } = await api(page, 'POST', `/${project}/documents`, body);
  const place = `/${project}/documents/${id}`;
  let after: string | null = null;
  const sections: string[] = [];
  for (const heading of headings) {
    after = (await api(page, 'POST', `${place}/sections`, { heading, level: 1, after })).id;
    sections.push(after as string);
  }
  return { place, sections, editor: `/projects/${project}/chapters/${id}` };
}

/** Puts these paragraphs into one section, in place of what it had. */
export async function write(page: Page, place: string, section: string, ...paragraphs: string[]) {
  const at = `${place}/sections/${section}`;
  const { heading, level, row_version } = await api(page, 'GET', at);
  const blocks = paragraphs.map((text) => ({ kind: 'paragraph', runs: [{ text }] }));
  await api(page, 'PUT', at, { heading, level, blocks }, row_version);
}

export const documentOf = (place: string) => place.split('/').at(-1) ?? '';

/** Runs Recon through the API and waits until it is over. Gives the weak points. */
export async function runRecon(page: Page, place: string) {
  await api(page, 'POST', `${place}/recon`);
  let found = await api(page, 'GET', `${place}/recon`);
  await expect(async () => {
    found = await api(page, 'GET', `${place}/recon`);
    expect(found.audit.status).toBe('succeeded');
  }).toPass({ timeout: 60_000 });
  return found.issues;
}
