import { randomUUID } from 'node:crypto';
import AxeBuilder from '@axe-core/playwright';
import { expect, type Page } from '@playwright/test';
import sharp from 'sharp';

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

/** Words that stand on the picture itself, where axe cannot measure. The brightest and the darkest
 *  spots behind each one are what count. */
async function tooFaintOverScene(page: Page): Promise<string[]> {
  const spots = await page.evaluate(() => {
    if (!document.querySelector('[data-world]')) return [];
    const canvas = document.createElement('canvas').getContext('2d', { willReadFrequently: true });
    const rgba = (colour: string) => {
      if (!canvas) return [0, 0, 0, 0];
      canvas.clearRect(0, 0, 1, 1);
      canvas.fillStyle = colour;
      canvas.fillRect(0, 0, 1, 1);
      return [...canvas.getImageData(0, 0, 1, 1).data];
    };
    const found: { text: string; box: number[]; colour: number[]; large: boolean }[] = [];
    const walk = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
    while (walk.nextNode()) {
      const node = walk.currentNode;
      const parent = node.parentElement;
      if (
        !parent ||
        !node.textContent?.trim() ||
        !parent.checkVisibility({ opacityProperty: true })
      )
        continue;
      let solid = false;
      for (let e: Element | null = parent; e; e = e.parentElement) {
        if (e !== document.body && e !== document.documentElement)
          solid ||= rgba(getComputedStyle(e).backgroundColor)[3] === 255;
      }
      if (solid) continue;
      const range = document.createRange();
      range.selectNodeContents(node);
      const style = getComputedStyle(parent);
      const size = Number.parseFloat(style.fontSize);
      for (const r of range.getClientRects()) {
        // Only where the letters are: a focus ring may pass through the gap between two lines.
        const gap = r.height * 0.2;
        const [x, y] = [Math.max(0, r.left), Math.max(0, r.top + gap)];
        const [w, h] = [
          Math.min(innerWidth, r.right) - x,
          Math.min(innerHeight, r.bottom - gap) - y,
        ];
        if (w < 3 || h < 3) continue;
        // Behind something, or half behind it, such as the bar at the bottom of a phone.
        const covered = [y + 1, y + h / 2, y + h - 1].some((spot) => {
          const seen = document.elementFromPoint(x + w / 2, spot);
          return seen && !parent.contains(seen) && !seen.contains(parent);
        });
        if (covered) continue;
        const large = size >= 24 || (size >= 18.6 && Number(style.fontWeight) >= 700);
        const text = node.textContent.trim().slice(0, 40);
        found.push({ text, box: [x, y, w, h], colour: rgba(style.color), large });
      }
    }
    return found;
  });
  if (!spots.length) return [];
  const hidden = await page.addStyleTag({
    content: '*, ::placeholder { color: transparent !important; text-shadow: none !important }',
  });
  const shot = await page.screenshot({ scale: 'css' });
  await hidden.evaluate((e) => e.parentNode?.removeChild(e));
  const { data, info } = await sharp(shot)
    .removeAlpha()
    .raw()
    .toBuffer({ resolveWithObject: true });
  const light = ([r, g, b]: number[]) => {
    const part = (n = 0) => (n <= 10 ? n / 3294 : ((n / 255 + 0.055) / 1.055) ** 2.4);
    return 0.2126 * part(r) + 0.7152 * part(g) + 0.0722 * part(b);
  };
  const faint: string[] = [];
  for (const { text, box, colour, large } of spots) {
    const [x = 0, y = 0, w = 0, h = 0] = box.map(Math.floor);
    const behind: number[] = [];
    for (let j = y; j < Math.min(y + h, info.height); j++) {
      for (let i = x; i < Math.min(x + w, info.width); i++) {
        const at = (j * info.width + i) * 3;
        behind.push(light([...data.subarray(at, at + 3)]));
      }
    }
    behind.sort((a, b) => a - b);
    const own = light(colour);
    // One stray spark does not hide a letter, so the outer one per cent is left out.
    const ends = [0.01, 0.99].map((part) => behind[Math.floor(behind.length * part)] ?? 0);
    const worst = Math.min(
      ...ends.map((b) => (Math.max(own, b) + 0.05) / (Math.min(own, b) + 0.05)),
    );
    if (worst < (large ? 3 : 4.5)) faint.push(`${text}: ${worst.toFixed(1)}`);
  }
  return faint;
}

/** Rules for every screen: readable by everyone, and never scrolls sideways, even with big text. */
export async function screenIsSound(page: Page) {
  // Colours are measured at rest. A tip that is just fading in has another one for a moment.
  await page.emulateMedia({ reducedMotion: 'reduce' });
  const found = await new AxeBuilder({ page })
    .withTags(['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa'])
    .disableRules('target-size')
    .analyze();
  const faint = await tooFaintOverScene(page);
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
  expect(faint, 'hard to read over the scene').toEqual([]);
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

export const DRY = {
  title: 'Dry wells in Dodoma after five years',
  authors: [{ family: 'Komba', given: 'Asha' }],
  year: 2020,
  doi: '10.5555/dry',
};
/** Puts a source into the library and waits until it was looked up. Without details, a real one. */
export async function addSource(page: Page, project: string, details: object = DRY) {
  const { id } = await api(page, 'POST', `/${project}/references`, { details });
  let source = await api(page, 'GET', `/${project}/references/${id}`);
  await expect(async () => {
    source = await api(page, 'GET', `/${project}/references/${id}`);
    expect(source.checking).toBeNull();
  }).toPass({ timeout: 40_000 });
  return source;
}
