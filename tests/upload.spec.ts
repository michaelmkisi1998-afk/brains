import { createHash } from 'node:crypto';
import { readFileSync } from 'node:fs';
import { expect, type Page, test } from '@playwright/test';
import { api, enlist, newEmail, newProject, problem, screenIsSound } from './help';

// One real upload takes most of a minute, so one test does it once, on both screen sizes.
test.skip(({ isMobile }) => !!isMobile, 'This test makes its own window as narrow as a phone');
const WORD = 'api/practice/1-short-proposal.docx';
const DESKTOP = { width: 1280, height: 720 };
const PHONE = { width: 360, height: 740 };

async function bothSizes(page: Page, name: string, path: (name: string) => string) {
  for (const [size, viewport] of Object.entries({ desktop: DESKTOP, phone: PHONE })) {
    await page.setViewportSize(viewport);
    await screenIsSound(page);
    await page.screenshot({ path: path(`${name}-${size}.png`) });
  }
  await page.setViewportSize(DESKTOP);
}

test('bring a Word file, leave, come back, correct it and confirm', async ({
  page,
  context,
}, info) => {
  test.setTimeout(240_000);
  const blocked: string[] = [];
  context.on('console', (m) => {
    if (m.text().includes('Content Security Policy')) blocked.push(m.text());
  });
  await enlist(page, newEmail('bring'));
  const project = await newProject(page);
  await page.goto(`/projects/${project}`);
  await bothSizes(page, 'briefing', (file) => info.outputPath(file));
  await page.getByRole('link', { name: /I have a document/ }).click();

  await page.getByRole('button', { name: 'Upload this document' }).click();
  await expect(problem(page).first()).toContainText('Choose a file first');
  await bothSizes(page, 'upload', (file) => info.outputPath(file));
  const input = page.locator('input[type=file]');
  await input.setInputFiles({
    name: 'old.doc',
    mimeType: 'application/msword',
    buffer: Buffer.from('x'),
  });
  // At the top of the form and beside the field.
  await expect(page.getByText('This is an older Word file')).toHaveCount(2);
  await input.setInputFiles(WORD);
  await expect(page.getByLabel('Title')).toHaveValue('1-short-proposal');
  await page.getByLabel('Title').fill('Wells of Dodoma');
  const started = Date.now();
  await page.getByRole('button', { name: 'Upload this document' }).click();
  await expect(
    page.getByRole('listitem').filter({ hasText: 'Checking for viruses' }),
  ).toContainText('now');
  await bothSizes(page, 'checking', (file) => info.outputPath(file));

  // Closing the page does not stop it, and the next page finds it.
  await page.close();
  const next = await context.newPage();
  await next.goto(`/projects/${project}`);
  await next.getByRole('link', { name: 'See how far it is' }).click();
  await expect(next.getByRole('heading', { name: 'Check the find' })).toBeVisible({
    timeout: 150_000,
  });
  console.log(`Ready to check after ${((Date.now() - started) / 1000).toFixed(0)} s`);
  await bothSizes(next, 'check', (file) => info.outputPath(file));

  const found = next.getByRole('region', { name: 'Headings found' });
  const paper = next.getByRole('region', { name: 'Your document' });
  const headings = async () =>
    (await api(next, 'GET', `/${project}/documents/${new URL(next.url()).pathname.split('/')[4]}`))
      .sections as { heading: string; unsure: boolean }[];
  const before = await headings();
  const doubt = before.filter((s) => s.unsure).length;
  expect(doubt).toBeGreaterThan(0);

  // The uncertain ones come first. Choosing one goes to its place.
  const first = found.getByRole('listitem').first();
  await expect(first).toContainText('Not sure. Please check.');
  await first.getByRole('button').first().click();
  const name = before.find((s) => s.unsure)?.heading as string;
  await expect(paper.getByRole('heading', { name, exact: true }).first()).toBeInViewport();
  await next.screenshot({ path: info.outputPath('check-chosen.png') });
  await first.getByRole('button', { name: 'Correct' }).click();
  await expect(next.getByText('Not sure. Please check.')).toHaveCount(2 * (doubt - 1));

  // Edit, then "Not this", then undo.
  const last = found.getByRole('listitem').last();
  await last.getByRole('button').first().click();
  await last.getByRole('button', { name: 'Edit' }).click();
  await last.getByLabel('Heading').fill('Corrected heading');
  await last.getByLabel('Level').selectOption('2');
  await last.getByRole('button', { name: 'Save' }).click();
  await expect(paper.getByRole('heading', { name: 'Corrected heading' })).toBeAttached();
  await last.getByRole('button', { name: 'Not this' }).click();
  await expect(next.getByText('“Corrected heading” is now ordinary text.')).toBeVisible();
  expect(await headings()).toHaveLength(before.length - 1);
  await next.getByRole('button', { name: 'Undo', exact: true }).click();
  await expect.poll(async () => (await headings()).at(-1)?.heading).toBe('Corrected heading');

  // A paragraph that is really a heading.
  await found.getByLabel('Show paragraphs that could be headings').check();
  await paper.getByRole('button', { name: 'Make this a heading' }).last().click();
  await expect.poll(async () => (await headings()).length).toBe(before.length + 1);

  // The file itself is still there, byte for byte.
  const saving = next.waitForEvent('download');
  await next.getByRole('button', { name: 'Download the original' }).click();
  const hash = (path: string) => createHash('sha256').update(readFileSync(path)).digest('hex');
  expect(hash(await (await saving).path())).toBe(hash(WORD));

  await next.getByRole('button', { name: 'This is right' }).click();
  await expect(next.getByRole('textbox', { name: /^Text of/ })).toBeVisible();
  await expect(next.getByText('You have not checked yet')).toHaveCount(0);
  await bothSizes(next, 'editor', (file) => info.outputPath(file));

  // The same file again is not sent twice, and leads to the same document.
  await next.goto(`/projects/${project}/chapters/new`);
  await next.locator('input[type=file]').setInputFiles(WORD);
  await next.getByRole('button', { name: 'Upload this document' }).click();
  await expect(next.getByRole('heading', { name: 'Check the find' })).toBeVisible();
  expect((await api(next, 'GET', `/${project}/documents`)).items).toHaveLength(1);
  expect(blocked).toEqual([]);
});

test('a bad file is refused in plain words, and a lost line is waited for', async ({
  page,
  context,
}) => {
  test.setTimeout(150_000);
  await enlist(page, newEmail('bad'));
  await page.goto(`/projects/${await newProject(page)}/chapters/new`);
  await page.locator('input[type=file]').setInputFiles({
    ...{ name: 'fake.pdf', mimeType: 'application/pdf' },
    buffer: Buffer.from(`This is not a PDF. ${Date.now()}`),
  });
  await context.setOffline(true);
  await page.getByRole('button', { name: 'Upload this document' }).click();
  await expect(page.getByText('No connection. We will go on by ourselves')).toBeVisible();
  await context.setOffline(false);
  await expect(page.getByText('Checking for viruses')).toBeVisible();
  await expect(problem(page)).toContainText('This is not the type of file that it says it is', {
    timeout: 120_000,
  });
  await expect(problem(page)).toBeFocused();
  await screenIsSound(page);
});

test('pictures and joined cells are shown, and come back unchanged after an edit', async ({
  page,
}, info) => {
  test.setTimeout(240_000);
  const blocked: string[] = [];
  page.on('console', (m) => m.text().includes('Content Security Policy') && blocked.push(m.text()));
  await enlist(page, newEmail('picture'));
  const project = await newProject(page);
  await page.goto(`/projects/${project}/chapters/new`);
  await page.locator('input[type=file]').setInputFiles('tests/picture-and-table.docx');
  await page.getByRole('button', { name: 'Upload this document' }).click();
  await expect(page.getByRole('heading', { name: 'Check the find' })).toBeVisible({
    timeout: 200_000,
  });
  const loads = async () => {
    const picture = page.getByRole('img', { name: 'Picture from your document' });
    await picture.scrollIntoViewIfNeeded();
    await expect
      .poll(() => picture.evaluate((e) => (e as HTMLImageElement).naturalWidth))
      .toBeGreaterThan(0);
  };
  await loads();

  const [{ id }] = (await api(page, 'GET', `/${project}/documents`)).items;
  const place = `/${project}/documents/${id}`;
  const [{ id: section }] = (await api(page, 'GET', place)).sections;
  const blocks = async () => (await api(page, 'GET', `${place}/sections/${section}`)).blocks;
  const before = await blocks();
  expect(before.map((b: { kind: string }) => b.kind)).toEqual(
    expect.arrayContaining(['paragraph', 'figure', 'table']),
  );
  await page.getByRole('button', { name: 'This is right' }).click();
  const paper = page.getByRole('textbox', { name: 'Text of Results' });
  await expect(paper).toBeVisible();
  await loads();
  await page.screenshot({ path: info.outputPath('picture.png'), fullPage: true });
  await paper.getByText('The last line.').click();
  await page.keyboard.press('End');
  await page.keyboard.type(' Edited.');
  await expect.poll(async () => JSON.stringify(await blocks())).toContain('The last line. Edited.');
  const after = await blocks();
  expect(after.slice(0, -1)).toEqual(before.slice(0, -1));
  expect(blocked).toEqual([]);
});
