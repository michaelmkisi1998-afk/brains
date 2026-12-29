import { readFileSync } from 'node:fs';
import { expect, type Page, test } from '@playwright/test';
import { api, enlist, newDocument, newEmail, newProject, screenIsSound } from './help';
import { pdfPages, unzip } from './open-files';

// One export is slow, so one test does it once, on both screen sizes.
test.skip(({ isMobile }) => !!isMobile, 'This test makes its own window as narrow as a phone');

const SENTENCE = 'People in the invented village walk far to fetch clean water every single day. ';

async function download(page: Page, name: RegExp): Promise<Buffer> {
  const saving = page.waitForEvent('download');
  await page.getByRole('button', { name }).click();
  return readFileSync(await (await saving).path());
}

test('from a school to a Word and a PDF file, with a broken rule told', async ({ page }, info) => {
  test.setTimeout(240_000);
  await enlist(page, newEmail('export'));
  const project = await newProject(page);
  const { place, sections, editor } = await newDocument(page, project, 'Introduction');
  const blocks = Array.from({ length: 24 }, () => ({
    kind: 'paragraph',
    runs: [{ text: SENTENCE.repeat(6).trim() }],
  }));
  const at = `${place}/sections/${sections[0]}`;
  const { row_version } = await api(page, 'GET', at);
  await api(page, 'PUT', at, { heading: 'Introduction', level: 1, blocks }, row_version);
  const all = await (await page.request.get('/api/v1/schools')).json();
  const udsm = all.items.find((s: { short_name: string }) => s.short_name === 'UDSM');
  await api(page, 'PUT', `/${project}/rules/school`, { school_id: udsm.id });
  const own = { value: 2, applies_to: 'proposal', reason: 'To see it fail' };
  await api(page, 'PUT', `/${project}/rules/own/most_pages`, own);

  // What was typed a moment ago is in the files too, and so is a letter that the font lacks.
  await page.goto(editor);
  await page.getByRole('textbox', { name: /^Text of/ }).click();
  await page.keyboard.press('Control+End');
  await page.keyboard.type(' Typed just now \u2603');
  await page.getByRole('button', { name: /Export$/ }).click();
  await expect(page.getByRole('heading', { name: 'Extraction', exact: true })).toBeVisible();
  await expect(page.getByText('Making the Word and PDF files')).toBeVisible();
  await screenIsSound(page);
  await expect(page.getByRole('heading', { name: 'Extraction complete.' })).toBeVisible({
    timeout: 150_000,
  });

  const newest = page.getByRole('article').first();
  const line = (name: string) => newest.getByRole('listitem').filter({ hasText: name });
  await expect(newest).toContainText('You can still use the files. It is your decision.');
  await expect(line('Most pages')).toContainText('at most 2 pages, but we counted');
  await expect(line('Most pages')).toContainText('Shorten the text');
  await expect(line('Font:')).toContainText('On page');
  await expect(line('Line spacing')).toContainText('as UDSM asks');
  await expect(line('Left margin')).toContainText('4.0 cm, as the common rules ask');
  console.log(await line('Font:').innerText());
  for (const [size, width] of Object.entries({ desktop: 1280, phone: 360 })) {
    await page.setViewportSize({ width, height: 740 });
    await screenIsSound(page);
    await page.screenshot({ path: info.outputPath(`export-${size}.png`), fullPage: true });
  }

  const pdf = await download(page, /Download PDF/);
  expect(pdf.subarray(0, 5).toString()).toBe('%PDF-');
  const [made] = (await api(page, 'GET', `${place}/exports`)).items;
  expect(pdfPages(pdf)).toBe(made.pages);
  expect(made.pages).toBeGreaterThan(2);
  await expect(newest).toContainText(`${made.pages} pages`);
  const word = unzip(await download(page, /Download Word/));
  const inside = word.get('word/document.xml')?.toString() ?? '';
  expect(inside).toContain('Typed just now \u2603');
  expect(inside).toMatch(/w:left="226[78]"/); // 4 cm, in twentieths of a point.
  expect(word.has('[Content_Types].xml')).toBe(true);

  // The next export stands above it, and the first one stays with its version.
  await page.reload();
  await page.getByRole('button', { name: 'Export the newest text' }).press('Enter');
  await expect(page.getByRole('heading', { name: 'Earlier exports' })).toBeVisible();
  await expect(page.getByRole('article')).toHaveCount(2);
  await expect(page.getByRole('article').last()).toContainText(`Version ${made.version}`);
});

test('when the text cannot be saved, no export is started', async ({ page, context }) => {
  await enlist(page, newEmail('no-export'));
  const { place, editor } = await newDocument(page, await newProject(page), 'One');
  await page.goto(editor);
  await page.getByRole('textbox', { name: /^Text of/ }).click();
  await context.route('**/sections/**', (route) =>
    route.request().method() === 'PUT' ? route.abort() : route.continue(),
  );
  await page.keyboard.type('Only here');
  await page.getByRole('button', { name: /Export$/ }).click();
  await expect(page.getByText('so no export was started')).toBeVisible();
  expect((await api(page, 'GET', `${place}/exports`)).items).toEqual([]);
  await page.goto(editor.replace(/chapters.*/, 'exports'));
  await expect(page.getByText('Some text on this device has not been sent')).toBeVisible();
});

test('a mission is complete only when the checks pass and the researcher says so', async ({
  page,
}, info) => {
  test.setTimeout(240_000);
  await enlist(page, newEmail('mission'));
  await page.goto('/account');
  await expect(page.getByText('Recruit', { exact: true })).toBeVisible();
  await expect(page.getByText('Finish 1 more to become Scout.')).toBeVisible();
  const project = await newProject(page);
  const { place, sections } = await newDocument(page, project, 'Introduction');
  const at = `${place}/sections/${sections[0]}`;
  const { row_version } = await api(page, 'GET', at);
  const blocks = [{ kind: 'paragraph', runs: [{ text: SENTENCE.repeat(6).trim() }] }];
  await api(page, 'PUT', at, { heading: 'Introduction', level: 1, blocks }, row_version);
  await page.goto(`/projects/${project}/exports`);
  await page.getByRole('button', { name: /Extract|Make/ }).click();
  await expect(page.getByText('when the files are ready')).toBeVisible();
  const finish = page.getByRole('button', { name: /This part is finished/ });
  await expect(finish).toHaveCount(0);
  await expect(finish).toBeVisible({ timeout: 150_000 });
  await screenIsSound(page);
  await finish.click();
  const done = page.getByRole('heading', { name: 'Mission complete' });
  await expect(done).toBeFocused();
  await expect(page.getByText('First Strike.')).toBeVisible();
  await expect(page.getByText('Your rank is now Scout.')).toBeVisible();
  await expect(page.getByText('does not mean that your university accepted it')).toBeVisible();
  for (const [size, width] of Object.entries({ desktop: 1280, phone: 360 })) {
    await page.setViewportSize({ width, height: 740 });
    await screenIsSound(page);
    await page.screenshot({ path: info.outputPath(`mission-${size}.png`), fullPage: true });
  }
  await page.reload();
  await expect(done).toBeVisible();
  await page.goto('/account');
  await expect(page.getByText('Scout', { exact: true })).toBeVisible();
  await expect(page.getByText('1 finished mission')).toBeVisible();
});
