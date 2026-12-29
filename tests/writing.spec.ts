import { expect, type Page, test } from '@playwright/test';
import { api, enlist, newDocument, newEmail, newProject, screenIsSound } from './help';

const paper = (page: Page) => page.getByRole('textbox', { name: /^Text of/ });
const saved = (page: Page) => page.locator('[data-state=saved]');
const kept = (page: Page) => page.locator('[data-state=offline]');

async function start(page: Page, ...headings: string[]) {
  await enlist(page, newEmail('write'));
  const made = await newDocument(page, await newProject(page), ...headings);
  await page.goto(made.editor);
  await expect(paper(page)).toBeVisible();
  const words = async (n = 0) =>
    (await api(page, 'GET', `${made.place}/sections/${made.sections[n]}`)).blocks
      .map((b: { runs: { text: string }[] }) => b.runs.map((r) => r.text).join(''))
      .join('\n');
  return { ...made, words };
}
async function write(page: Page, text: string) {
  await paper(page).click();
  await page.keyboard.press('Control+End');
  await page.keyboard.type(text);
}

test('an empty document from the briefing to a saved version, and back', async ({ page }, info) => {
  test.setTimeout(120_000);
  // The editor is large, so no other page may load it.
  const scripts: Promise<boolean>[] = [];
  page.on('response', (got) => {
    if (!/_next.*\.js/.test(got.url())) return;
    scripts.push(
      got
        .text()
        .then((text) => text.includes('ProseMirror-selectednode'))
        .catch(() => false),
    );
  });
  const loaded = async () => (await Promise.all(scripts)).includes(true);
  await enlist(page, newEmail('empty'));
  await page.goto(`/projects/${await newProject(page)}`);
  await page.getByRole('link', { name: /Start an empty document/ }).click();
  await screenIsSound(page);
  await page.getByLabel('Title').fill('Wells of Dodoma');
  await page.getByRole('button', { name: 'Create document' }).click();
  await expect(page.getByText('This document is empty')).toBeVisible();
  await screenIsSound(page);
  expect(await loaded()).toBe(false);
  await page.getByLabel('Heading', { exact: true }).fill('Background');
  await page.getByRole('button', { name: 'Add', exact: true }).click();
  await write(page, 'Water is far.');
  expect(await loaded()).toBe(true);
  await expect(page.locator('[data-state]')).toHaveText(/Securing…/);
  await expect(saved(page)).toHaveText(/Secured \d\d:\d\d/);
  await screenIsSound(page);
  await page.screenshot({ path: info.outputPath('writing.png'), fullPage: true });

  await page.getByLabel('Name').fill('First try');
  await page.getByRole('button', { name: 'Save version' }).click();
  await expect(page.getByText('Secured. Version 2 saved.')).toBeVisible();
  await write(page, ' Wells are dry.');
  await page.keyboard.press('Control+s');
  await expect(page.getByText('Secured. Version 3 saved.')).toBeVisible();

  await page.getByRole('button', { name: 'Look: Version 2' }).click();
  const old = page.getByRole('article', { name: 'Version 2' });
  await expect(old).toContainText('Water is far.');
  await expect(old).not.toContainText('Wells are dry.');
  await screenIsSound(page);
  await page.screenshot({ path: info.outputPath('version.png'), fullPage: true });
  await page.getByRole('button', { name: 'Bring back this version' }).click();
  await expect(paper(page)).toHaveText('Water is far.');
  await page.getByRole('button', { name: 'Look: Version 4' }).click();
  await expect(page.getByRole('article', { name: 'Version 4' })).toContainText('Wells are dry.');
});

/** Keeps the device store busy, as on a slow disk, so that every write waits until it is let go. */
const holdStore = (page: Page) =>
  page.evaluate(
    () =>
      new Promise<void>((held) => {
        const ask = indexedDB.open('brains', 1);
        ask.onsuccess = () => {
          const drafts = ask.result.transaction('drafts', 'readwrite').objectStore('drafts');
          const again = () => {
            if ('letGo' in window) return;
            drafts.count().onsuccess = again;
            held();
          };
          again();
        };
      }),
  );
/** What the store holds once every write that was waiting has finished. */
const keptText = (page: Page) =>
  page.evaluate(async () => {
    const db = await new Promise<IDBDatabase>((done) => {
      const ask = indexedDB.open('brains', 1);
      ask.onsuccess = () => done(ask.result);
    });
    const read = () =>
      new Promise<{ text: { blocks: { runs: { text: string }[] }[] } }[]>((done) => {
        // As a writer, it waits its turn behind the others.
        const step = db.transaction('drafts', 'readwrite');
        const all = step.objectStore('drafts').getAll();
        step.oncomplete = () => done(all.result);
      });
    await read(); // One write may start another with newer text, and that one is before the next read.
    const drafts = await read();
    return drafts.map((d) => d.text.blocks.flatMap((b) => b.runs.map((r) => r.text)).join(''));
  });

test('closing the browser while typing loses nothing', async ({ page, context }) => {
  const { editor, words } = await start(page, 'One');
  const typed = 'The last word I typed';
  // Nothing can reach BRAINS, not even while the page closes, so only this device has the text.
  await context.setOffline(true);
  // The page would also write again each time it tries to send. Its clock stands still instead.
  await context.clock.install();
  await context.clock.pauseAt(Date.now() + 60_000);
  await holdStore(page);
  await write(page, typed);

  // While the text is not on the device yet, the person is asked before it is lost.
  const asked = page.waitForEvent('dialog');
  await page.close({ runBeforeUnload: true });
  const question = await asked;
  expect(question.type()).toBe('beforeunload');
  await question.dismiss();
  await expect(paper(page)).toHaveText(typed);

  // Once it is there, nobody is asked, and nothing is lost.
  await page.evaluate(() => Object.assign(window, { letGo: true }));
  await expect.poll(() => keptText(page)).toEqual([typed]);
  const dialogs: string[] = [];
  page.on('dialog', async (dialog) => {
    dialogs.push(dialog.type());
    await dialog.accept();
  });
  const closed = page.waitForEvent('close');
  await page.close({ runBeforeUnload: true });
  await closed;
  expect(dialogs).toEqual([]);

  await context.clock.resume();
  await context.setOffline(false);
  expect(await words()).toBe('');
  const next = await context.newPage();
  await next.goto(editor);
  await expect(paper(next)).toHaveText(typed);
  await expect(next.getByText('that had not been sent')).toBeVisible();
  await expect(saved(next)).toBeVisible();
  expect(await words()).toBe(typed);
});

test('text that another page could not send comes back when that page is gone', async ({
  page,
  context,
}) => {
  const { editor, words } = await start(page, 'One');
  await page.route('**/sections/*', (route) =>
    route.request().method() === 'PUT' ? route.fulfill({ status: 503 }) : route.continue(),
  );
  await write(page, 'From the first page');
  await expect.poll(() => keptText(page)).toEqual(['From the first page']);
  const next = await context.newPage();
  await next.goto(editor);
  // The first page still has it, so nothing is taken from it.
  await expect(paper(next)).toHaveText('');
  await page.close();
  await expect(paper(next)).toHaveText('From the first page');
  await expect(next.getByText('that had not been sent')).toBeVisible();
  await expect(saved(next)).toBeVisible();
  expect(await words()).toBe('From the first page');
  await write(next, ', and more');
  await expect(saved(next)).toBeVisible();
  await expect.poll(words).toBe('From the first page, and more');
});

test('offline the text stays here, and it is sent when the line is back', async ({
  page,
  context,
}) => {
  const { words, sections } = await start(page, 'One', 'Two');
  await write(page, 'Sent.');
  await expect(saved(page)).toBeVisible();
  await context.setOffline(true);
  await write(page, ' Not sent.');
  await expect(kept(page)).toHaveText(/Offline\. Kept on this device/);
  expect(await words()).toBe('Sent.');
  await context.setOffline(false);
  await expect(saved(page)).toBeVisible();
  expect(await words()).toBe('Sent. Not sent.');
  expect(sections).toHaveLength(2);
});

test('two tabs never replace each other without asking', async ({ page, context }, info) => {
  const { editor, words } = await start(page, 'One');
  const other = await context.newPage();
  await other.goto(editor);
  await expect(paper(other)).toBeVisible();
  // This tab must not see the other text before it sends its own, as when both type at once.
  let blind = true;
  await page.route('**/sections/*', (route) =>
    blind && route.request().method() === 'GET' ? route.abort() : route.continue(),
  );
  await write(other, 'From the other tab');
  await expect.poll(() => words()).toBe('From the other tab');
  await write(page, 'From this tab');
  blind = false;
  await expect(
    page.getByRole('heading', { name: 'This section was changed somewhere else' }),
  ).toBeVisible();
  expect(await words()).toBe('From the other tab');
  await screenIsSound(page);
  await page.screenshot({ path: info.outputPath('clash.png'), fullPage: true });
  await page.getByRole('button', { name: 'Keep my text' }).click();
  await expect(paper(page)).toHaveText('From this tab');
  await expect.poll(() => words()).toBe('From this tab');
  // The text that lost is in the versions, and the other tab follows.
  await expect(page.getByText('Before another text was replaced')).toBeVisible();
  await page.getByRole('button', { name: 'Look: Version 2' }).click();
  await expect(page.getByRole('article')).toContainText('From the other tab');
  await other.evaluate(() => window.dispatchEvent(new Event('focus')));
  await expect(paper(other)).toHaveText('From this tab');
});

test('write, format, move and remove by keyboard only', async ({ page, isMobile }) => {
  const { words, place } = await start(page, 'One', 'Two');
  await page.getByRole('textbox', { name: 'Section heading' }).focus();
  await page.keyboard.press('Tab');
  await page.keyboard.press('Tab');
  await expect(paper(page)).toBeFocused();
  await page.keyboard.type('Plain ');
  await page.keyboard.press('Alt+F10');
  await expect(page.getByRole('combobox', { name: 'Paragraph' })).toBeFocused();
  await page.keyboard.press('ArrowRight');
  await expect(page.getByRole('button', { name: 'Bold' })).toBeFocused();
  await page.keyboard.press('Enter');
  await expect(paper(page)).toBeFocused();
  await page.keyboard.type('strong');
  await expect(paper(page).locator('strong')).toHaveText('strong');
  // Tab leaves the text, so nobody is trapped in it.
  await page.keyboard.press('Tab');
  await expect(paper(page)).not.toBeFocused();
  await expect(saved(page)).toBeVisible();
  expect(await words()).toBe('Plain strong');

  const headings = async () =>
    (await api(page, 'GET', place)).sections.map((s: { heading: string }) => s.heading);
  if (isMobile) await page.locator('summary').first().press('Enter');
  await page.getByRole('button', { name: 'Move down' }).focus();
  await page.keyboard.press('Enter');
  await expect(page.getByText('“One” is now 2 of 2.')).toBeVisible();
  expect(await headings()).toEqual(['Two', 'One']);
  await page.getByRole('button', { name: 'Remove', exact: true }).focus();
  await page.keyboard.press('Enter');
  await expect(page.getByText('“One” was removed.')).toBeVisible();
  expect(await headings()).toEqual(['Two']);
  await page.getByRole('button', { name: /Undo$/ }).first().focus();
  await page.keyboard.press('Enter');
  await expect(paper(page)).toHaveText('Plain strong');
  expect(await headings()).toEqual(['Two', 'One']);
});

test('signing out asks about text that was not sent, and leaves nothing behind', async ({
  page,
  context,
}) => {
  const { editor } = await start(page, 'One');
  await context.route('**/sections/**', (route) =>
    route.request().method() === 'PUT' ? route.abort() : route.continue(),
  );
  await write(page, 'My private words');
  await expect(kept(page)).toBeVisible();
  await page.getByRole('button', { name: /Sign off/ }).click();
  await expect(page.getByRole('dialog')).toContainText('has not reached BRAINS yet');
  await expect(page.getByRole('button', { name: 'Stay signed in' })).toBeFocused();
  await screenIsSound(page);
  await page.keyboard.press('Escape');
  await expect(paper(page)).toHaveText('My private words');
  await page
    .getByRole('button', { name: /Sign off/ })
    .first()
    .click();
  await page.getByRole('button', { name: /lose this text/ }).click();
  await expect(page).toHaveURL('/sign-in');
  const left = await page.evaluate(
    () =>
      new Promise((done) => {
        const ask = indexedDB.open('brains', 1);
        ask.onsuccess = () => {
          const all = ask.result.transaction('drafts').objectStore('drafts').getAll();
          all.onsuccess = () => done(all.result);
        };
      }),
  );
  expect(left).toEqual([]);
  await page.goto(editor);
  await expect(page).toHaveURL('/sign-in');
});

test('a new title and kind, and a lost answer that does not make two', async ({ page }) => {
  const { place } = await start(page, 'One');
  await page.getByRole('button', { name: 'Change title' }).click();
  await expect(page.getByLabel('Title', { exact: true })).toBeFocused();
  await page.getByLabel('Title', { exact: true }).fill('Wells and time');
  await page.getByLabel('What is it?').selectOption('Dissertation or thesis');
  await screenIsSound(page);
  await page.getByRole('button', { name: 'Save', exact: true }).click();
  await expect(page.getByRole('heading', { level: 1, name: 'Wells and time' })).toBeFocused();
  expect((await api(page, 'GET', place)).document).toMatchObject({
    title: 'Wells and time',
    kind: 'dissertation',
  });

  // BRAINS does it, but the answer never arrives, so the person presses the button again.
  let lose = true;
  await page.route('**/sections', async (route) => {
    if (route.request().method() !== 'POST' || !lose) return route.continue();
    lose = false;
    await route.fetch();
    await route.abort();
  });
  const list = page.locator('summary').first();
  if (!(await page.getByRole('button', { name: 'Add a section' }).isVisible())) await list.click();
  await page.getByRole('button', { name: 'Add a section' }).click();
  await page.getByLabel('Heading', { exact: true }).fill('Two');
  await page.getByRole('button', { name: 'Add', exact: true }).click();
  await expect(page.getByText('No connection. Check your internet')).toBeVisible();
  await page.getByRole('button', { name: 'Add', exact: true }).click();
  await expect(page.getByRole('textbox', { name: 'Text of Two' })).toBeVisible();
  expect((await api(page, 'GET', place)).sections).toHaveLength(2);
});

test('an upload that another browser began is found again', async ({ page }) => {
  await enlist(page, newEmail('elsewhere'));
  const project = await newProject(page);
  // The other browser asked to send this file, and then it was closed.
  const file = { name: 'chapter one.pdf', type: 'pdf', bytes: 9, sha256: 'ab'.repeat(32) };
  await api(page, 'POST', `/${project}/files`, file);
  await page.goto(`/projects/${project}`);
  await expect(page.getByText('“chapter one.pdf” is on its way.')).toBeVisible();
  await page.getByRole('link', { name: 'See how far it is' }).click();
  await screenIsSound(page);
  await page.getByRole('button', { name: 'Go on with chapter one.pdf' }).click();
  await expect(page.getByText('did not arrive in full')).toBeVisible();
});
