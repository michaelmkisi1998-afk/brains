import { expect, type Page, test } from '@playwright/test';
import {
  addSource,
  api,
  DRY,
  documentOf,
  enlist,
  newDocument,
  newEmail,
  newProject,
  problem,
  screenIsSound,
} from './help';

test.describe.configure({ timeout: 180_000 });

const PUMPS = {
  title: 'Hand pumps and dry wells in Kenya',
  authors: [
    { family: 'Otieno', given: 'Peter' },
    { family: 'Wanjiru', given: 'Mary' },
  ],
  year: 2018,
  doi: '10.5555/pumps',
};

async function library(page: Page, name: string) {
  await enlist(page, newEmail(name));
  const project = await newProject(page);
  return { project, address: `/projects/${project}/references` };
}
const line = (page: Page, title: string) => page.getByRole('button', { name: new RegExp(title) });
const real = (page: Page) => page.getByRole('region', { name: 'Verification' });

test('search for a source, see who was silent, add it and give it a use', async ({
  page,
}, info) => {
  const { project, address } = await library(page, 'search');
  const shot = (name: string) =>
    page.screenshot({ path: info.outputPath(`${name}.png`), fullPage: true });
  const aim = { kind: 'objective', content: 'To count the dry wells.' };
  await api(page, 'POST', `/${project}/research`, { ...aim, details: { scope: 'specific' } });
  await page.goto(address);
  await expect(page.getByText('No intel yet.')).toBeVisible();
  await expect(page.getByText('by searching or uploading a PDF')).toBeVisible();
  await screenIsSound(page);
  await shot('empty');

  await page.getByRole('button', { name: 'Add a source' }).click();
  await page.getByRole('button', { name: 'Search', exact: true }).click();
  await expect(problem(page)).toContainText('Type at least 3 letters.');
  // One supplier is down. The others still answer, and the page says who did not.
  await page.route('**/references/search', async (route) => {
    const got = await (await route.fetch()).json();
    const missing = [{ supplier: 'semantic_scholar', reason: 'slow' }];
    await route.fulfill({ json: { ...got, missing } });
  });
  await page.getByLabel('Words about the topic, or a DOI').fill('dry wells');
  await page.getByRole('button', { name: 'Search', exact: true }).click();
  await expect(page.getByText('2 sources found for “dry wells”.')).toBeVisible();
  await expect(page.getByText('Semantic Scholar did not answer: it took too long.')).toBeVisible();
  await screenIsSound(page);
  await shot('found');
  await page.unroute('**/references/search');

  await page.getByRole('button', { name: `Add to library: ${DRY.title}` }).click();
  await expect(page.getByText(`“${DRY.title}” is in your library.`)).toBeVisible();
  await page.getByRole('button', { name: 'Open it', exact: true }).click();
  await expect(page.getByRole('heading', { name: DRY.title })).toBeVisible();
  await expect(real(page)).toContainText('✓ Verified', { timeout: 30_000 });
  await expect(real(page)).toContainText('This work is real');
  await expect(page.getByText('We read the abstract, not the full paper.')).toBeVisible();
  await expect(page.getByLabel('Where the study was done')).toHaveValue('tanzania');
  await page.getByRole('checkbox', { name: /To count the dry wells/ }).check();
  await page.getByRole('button', { name: 'Save', exact: true }).click();
  await expect(page.getByText('What this source is for is saved.')).toBeFocused();
  await screenIsSound(page);
  await shot('source');

  await page.getByRole('button', { name: 'All sources' }).click();
  await expect(line(page, DRY.title)).toBeFocused();
  await expect(page.getByRole('region', { name: 'Coverage' })).toContainText('Tanzania1');
  await screenIsSound(page);
  await shot('library');
});

test('one search at a time, and a refusal says what to do', async ({ page }) => {
  const { address } = await library(page, 'busy');
  await page.goto(address);
  await page.getByRole('button', { name: 'Add a source' }).click();
  let [asked, answer] = [0, () => {}];
  const held = new Promise<void>((done) => {
    answer = done;
  });
  await page.route('**/references/search', async (route) => {
    asked += 1;
    await held;
    await route.fulfill({
      status: 429,
      contentType: 'application/problem+json',
      json: {
        ...{ status: 429, type: 'search_busy', title: 'Your last search is still running' },
        ...{ detail: 'Nothing was lost.', action: 'Try again shortly.' },
      },
    });
  });
  const words = page.getByLabel('Words about the topic, or a DOI');
  await words.fill('dry wells');
  await words.press('Enter');
  const button = page.locator('form', { has: words }).getByRole('button');
  await expect(button).toHaveAttribute('aria-disabled', 'true');
  await words.press('Enter');
  await button.click({ force: true });
  answer();
  await expect(problem(page)).toContainText('Your last search is still running');
  await expect(problem(page)).toContainText('Nothing was lost.');
  expect(asked).toBe(1);
  await expect(words).toHaveValue('dry wells');
  await expect(page.getByRole('button', { name: 'Search', exact: true })).toBeEnabled();
  await screenIsSound(page);

  // The server refuses a DOI that is far too long, and what was typed stays.
  await page.getByRole('radio', { name: 'Type it in, or send its PDF' }).check();
  await page.getByLabel('Title', { exact: true }).fill(DRY.title);
  await page.getByLabel('Family name').fill('Komba');
  await page.getByLabel(/^DOI/).fill(`10.5555/${'a'.repeat(300)}`);
  const refused = page.waitForResponse((r) => r.status() === 422);
  await page.getByRole('button', { name: 'Add to library' }).click();
  await refused;
  const refusal = problem(page).filter({ hasText: 'Something is missing or not valid' });
  await expect(refusal).toBeVisible();
  await expect(refusal).toBeFocused();
  await expect(page.getByLabel('Title', { exact: true })).toHaveValue(DRY.title);
});

test('a retracted source says so before and after it is added', async ({ page }, info) => {
  const { address } = await library(page, 'retracted');
  await page.goto(address);
  await page.getByRole('button', { name: 'Add a source' }).click();
  await page.getByLabel('Words about the topic, or a DOI').fill('10.1016/s0140-6736(97)11096-0');
  await page.getByRole('button', { name: 'Search', exact: true }).click();
  await expect(page.getByText('This source was retracted.')).toBeVisible();
  await page.getByRole('button', { name: /^Add to library/ }).click();
  await page.getByRole('button', { name: 'Open it', exact: true }).first().click();
  await expect(real(page)).toContainText('◆ Retracted', { timeout: 30_000 });
  await expect(page.getByText('Its journal has taken it back')).toBeVisible();
  await screenIsSound(page);
  await page.screenshot({ path: info.outputPath('retracted.png'), fullPage: true });
});

test('a source typed by hand is compared with the real one', async ({ page }, info) => {
  const { project, address } = await library(page, 'hand');
  await page.goto(address);
  await page.getByRole('button', { name: 'Add a source' }).click();
  await page.getByRole('radio', { name: 'Type it in, or send its PDF' }).check();
  await page.getByRole('button', { name: 'Add to library' }).click();
  await expect(problem(page)).toContainText('Give the source its title.');
  await page.getByLabel('Title', { exact: true }).fill(DRY.title);
  await page.getByLabel('First names or initials').fill('Asha');
  await page.getByLabel('Year').fill('two');
  await page.getByLabel('Web address').fill('wells.example');
  await page.getByRole('button', { name: 'Add to library' }).click();
  await expect(problem(page)).toContainText('Give the family name');
  await expect(problem(page)).toContainText('Enter a year such as 2020.');
  await expect(problem(page)).toContainText('A web address starts with http:// or https://');
  await screenIsSound(page);
  await page.screenshot({ path: info.outputPath('form.png'), fullPage: true });
  await page.getByLabel('Family name').fill('Komba');
  await page.getByLabel('Year').fill('2012');
  await page.getByLabel('Web address').fill('');
  await page.getByRole('button', { name: 'Add to library' }).click();
  await expect(real(page)).toContainText('Not verified: some details do not match', {
    timeout: 30_000,
  });
  await expect(real(page)).toContainText('Yours2012');
  await expect(real(page)).toContainText('The real one2020');
  await screenIsSound(page);
  await page.screenshot({ path: info.outputPath('different.png'), fullPage: true });
  await page.getByRole('button', { name: /Replace your details/ }).click();
  await expect(real(page)).toContainText('✓ Verified', { timeout: 30_000 });

  // It was changed somewhere else meanwhile: nothing typed is lost, and the next try is on it.
  await page.getByRole('button', { name: 'Edit the details' }).click();
  const { items } = await api(page, 'GET', `/${project}/references`);
  const [{ id, details, row_version }] = items;
  const body = { details, region: 'africa', objective_ids: [] };
  await api(page, 'PUT', `/${project}/references/${id}`, body, row_version);
  const form = page.getByRole('form', { name: 'Edit this source' });
  await form.getByLabel(/^Volume/).fill('7');
  await form.getByRole('button', { name: 'Save', exact: true }).click();
  await expect(problem(page).first()).toContainText('This was changed somewhere else');
  await expect(form.getByLabel(/^Volume/)).toHaveValue('7');
  await form.getByRole('button', { name: 'Save', exact: true }).click();
  await expect(page.getByText('Secured. The source is saved.')).toBeVisible();
  const now = await api(page, 'GET', `/${project}/references/${id}`);
  expect(now).toMatchObject({ region: 'africa', details: { volume: '7' } });
});

test('a pasted list, a source nobody knows, and one that is taken out', async ({ page }) => {
  const { address } = await library(page, 'list');
  await page.goto(address);
  await page.getByRole('button', { name: 'Add a source' }).click();
  await page.getByRole('radio', { name: 'Paste a list' }).check();
  await page
    .getByLabel('Your reference list')
    .fill(
      'Komba, A. (2020). Dry wells in Dodoma after five years.\n' +
        'Mfano, J. (2019). An invented report about invented village springs.\n???',
    );
  await page.getByRole('button', { name: 'Add these sources' }).click();
  await expect(page.getByText('Secured. 2 sources added.')).toBeVisible();
  await expect(page.getByText('1 line could not be read')).toBeVisible();
  await screenIsSound(page);
  await page.getByRole('button', { name: 'Close', exact: true }).click();
  const unknown = line(page, 'An invented report');
  await expect(unknown).toContainText('nobody could find it', { timeout: 40_000 });
  await unknown.click();
  await page.getByRole('button', { name: /Mark it as added by you/ }).click();
  await expect(real(page)).toContainText('Added by you');
  await expect(real(page)).not.toContainText('✓ Verified');

  await page.getByRole('button', { name: 'Remove this source' }).click();
  await expect(page.getByRole('button', { name: 'Keep it' })).toBeFocused();
  await expect(problem(page)).toContainText('Your text does not cite it.');
  await expect(problem(page)).toContainText('This cannot be undone.');
  await screenIsSound(page);
  await page.getByRole('button', { name: 'Remove the source' }).click();
  await expect(page.getByText('was removed from your library.')).toBeFocused();
  await expect(unknown).toHaveCount(0);
});

// Writing

const paper = (page: Page) => page.getByRole('textbox', { name: /^Text of/ });
const saved = (page: Page) => page.locator('[data-state=saved]');
const cites = (page: Page) => paper(page).locator('[data-cite]');

async function study(page: Page, name: string, ...headings: string[]) {
  const { project } = await library(page, name);
  const dry = await addSource(page, project);
  const pumps = await addSource(page, project, PUMPS);
  const made = await newDocument(page, project, ...headings);
  const runs = async (n = 0) =>
    (await api(page, 'GET', `${made.place}/sections/${made.sections[n]}`)).blocks.flatMap(
      (b: { runs?: { text: string; cite?: { sources: object[] } }[] }) => b.runs ?? [],
    );
  return { ...made, project, dry, pumps, runs };
}
async function put(page: Page, at: string, blocks: object[], heading = 'One') {
  const { level, row_version } = await api(page, 'GET', at);
  await api(page, 'PUT', at, { heading, level, blocks }, row_version);
}

test('put a citation in, change it, and take it out, by keyboard', async ({ page }, info) => {
  const { editor, runs, dry, pumps } = await study(page, 'cite', 'One');
  await page.goto(editor);
  await paper(page).click();
  await page.keyboard.type('Many wells are dry ');
  await page.keyboard.press('Alt+F10');
  await page.getByRole('button', { name: 'Cite a source' }).focus();
  await page.keyboard.press('Enter');
  const dialog = page.getByRole('dialog');
  await dialog.getByRole('button', { name: 'Put it in the text' }).click();
  await expect(problem(page)).toContainText('Choose at least one source.');
  await dialog.getByLabel('Choose from your library').fill('dodoma');
  await page.keyboard.press('Enter');
  await dialog.getByLabel('Place in the source').fill('p. 23');
  await screenIsSound(page);
  await page.screenshot({ path: info.outputPath('cite.png') });
  await dialog.getByRole('button', { name: 'Put it in the text' }).press('Enter');
  await expect(dialog).toHaveCount(0);
  await expect(cites(page)).toHaveText('(Komba, 2020, p. 23)');
  await expect(paper(page)).toBeFocused();
  await page.keyboard.type('. More.');
  await expect(saved(page)).toBeVisible();
  await expect
    .poll(async () => (await runs()).map((r: { text: string }) => r.text))
    .toEqual(['Many wells are dry ', '(Komba, 2020, p. 23)', '. More.']);
  expect((await runs())[1].cite.sources).toEqual([{ reference_id: dry.id, locator: 'p. 23' }]);
  await screenIsSound(page);
  await page.screenshot({ path: info.outputPath('cited.png'), fullPage: true });

  // The arrows choose it as a whole, a letter does not take its place, and Enter opens it.
  for (let n = 0; n < 8; n += 1) await page.keyboard.press('ArrowLeft');
  await expect(page.getByRole('button', { name: 'Change this citation' })).toBeVisible();
  await page.keyboard.type('!');
  await expect(paper(page)).toHaveText('Many wells are dry (Komba, 2020, p. 23)!. More.');
  await page.keyboard.press('Backspace');
  await page.keyboard.press('ArrowLeft');
  await page.keyboard.press('Enter');
  await dialog.getByRole('button', { name: `Add: ${PUMPS.title}` }).click();
  await dialog.getByRole('button', { name: 'Save the citation' }).click();
  await expect(cites(page)).toHaveText('(Komba, 2020, p. 23; Otieno & Wanjiru, 2018)');
  await expect(saved(page)).toBeVisible();
  await expect
    .poll(async () =>
      (await runs())[1].cite.sources.map((s: { reference_id: string }) => s.reference_id),
    )
    .toEqual([dry.id, pumps.id]);

  await cites(page).click();
  await dialog.getByRole('button', { name: 'Remove the citation' }).click();
  await expect(cites(page)).toHaveCount(0);
  await page.getByRole('button', { name: 'Undo typing' }).click();
  await expect(cites(page)).toHaveCount(1);
});

test('text around citations is edited, and every citation and list stays', async ({ page }) => {
  const { editor, runs, place, sections, dry } = await study(page, 'keep', 'One');
  const cite = { id: 'c-1', sources: [{ reference_id: dry.id, locator: '' }], narrative: true };
  const at = `${place}/sections/${sections[0]}`;
  await put(page, at, [
    {
      kind: 'paragraph',
      runs: [{ text: 'Komba (2020)', cite }, { text: ' counted them.' }],
    },
    { kind: 'contents', of: 'references' },
  ]);
  const { row_version } = await api(page, 'GET', at);
  await page.goto(editor);
  await expect(cites(page)).toHaveText('Komba (2020)');
  await expect(
    page.getByText('List of references. BRAINS writes it when you export.'),
  ).toBeVisible();
  // Looking changes nothing.
  await expect(saved(page)).toBeVisible();
  expect((await api(page, 'GET', at)).row_version).toBe(row_version);
  await paper(page).locator('p').first().click();
  await page.keyboard.press('End');
  await page.keyboard.type(' Twice.');
  await expect.poll(async () => (await runs()).at(-1).text).toBe(' counted them. Twice.');
  const { blocks } = await api(page, 'GET', at);
  expect(blocks[0].runs[0]).toMatchObject({ text: 'Komba (2020)', cite });
  expect(blocks[1]).toMatchObject({ kind: 'contents', of: 'references' });
});

test('without a connection a citation is kept, and it gets its look later', async ({
  page,
  context,
}) => {
  const { editor, runs, dry } = await study(page, 'offline', 'One');
  await page.goto(editor);
  await paper(page).click();
  await page.keyboard.type('Dry ');
  await expect(saved(page)).toBeVisible();
  const open = page.getByRole('button', { name: 'Cite a source' });
  await open.click(); // The library is asked for while there is a connection.
  const dialog = page.getByRole('dialog');
  await expect(dialog.getByRole('button', { name: `Add: ${DRY.title}` })).toBeVisible();
  await context.setOffline(true);
  await dialog.getByRole('button', { name: `Add: ${DRY.title}` }).click();
  await dialog.getByRole('button', { name: 'Put it in the text' }).click();
  await expect(cites(page)).toHaveText('[…]');
  await expect(page.getByText('The sources you chose are kept.')).toBeVisible();
  await expect(page.locator('[data-state=offline]')).toBeVisible();
  await screenIsSound(page);
  await context.setOffline(false);
  await expect(cites(page)).toHaveText('(Komba, 2020)');
  await expect(page.getByText('The sources you chose are kept.')).toHaveCount(0);
  await expect
    .poll(async () => (await runs()).at(-1).cite?.sources)
    .toEqual([{ reference_id: dry.id, locator: '' }]);
  await expect.poll(async () => (await runs()).at(-1).text).toBe('(Komba, 2020)');
});

// Claims

const claim = (page: Page, words: string) => page.getByRole('article', { name: words });

test('each claim shows its passage, or a warning that stays', async ({ page }, info) => {
  const { project, place, sections, dry, pumps } = await study(page, 'claims', 'One');
  const at = `${place}/sections/${sections[0]}`;
  const document = documentOf(place);
  const address = `/projects/${project}/claims?document=${document}`;
  const says = (text: string, id: string, source: string) => ({
    kind: 'paragraph',
    runs: [
      { text: `${text} ` },
      { text: '(x)', cite: { id, sources: [{ reference_id: source }] } },
      { text: '.' },
    ],
  });
  await page.goto(address);
  await expect(page.getByText('No claims on file.')).toBeVisible();
  await screenIsSound(page);
  const carried = 'Forty percent of the wells in Dodoma were dry';
  await put(page, at, [
    says(carried, 'a', dry.id),
    says('Schools have better roofs than hospitals', 'b', pumps.id),
  ]);
  await page.reload();
  await expect(page.getByText('No check has been made of these claims yet.')).toBeVisible();
  await expect(page.getByText('○ Not checked yet')).toHaveCount(2);
  await page.getByRole('button', { name: 'Start the check' }).click();
  await expect(page.getByText('Verification under way.')).toBeVisible();
  await expect(claim(page, 'Schools have')).toContainText('◆ Not supported', { timeout: 60_000 });
  await expect(claim(page, 'Schools have')).toContainText('The source does not say this.');
  await expect(claim(page, 'Schools have')).toContainText('Change the sentence or choose another');
  await screenIsSound(page);
  await page.screenshot({ path: info.outputPath('claims.png'), fullPage: true });
  await page.getByRole('radio', { name: /Carried by their source 1/ }).check();
  const fine = claim(page, carried);
  await expect(fine).toContainText('✓ Supported');
  await expect(fine.getByRole('blockquote').last()).toHaveText(
    'Forty percent of the wells in Dodoma were dry after five years.',
  );
  await expect(fine).toContainText('from its abstract');
  await expect(fine).toContainText('We read the abstract, not the full paper.');
  await screenIsSound(page);
  await page.screenshot({ path: info.outputPath('carried.png'), fullPage: true });

  // The warning is still there after another look, until the sentence itself changes.
  await put(page, at, [
    says(carried, 'a', dry.id),
    says('A quarter of the pumps had stopped within three years', 'b', pumps.id),
  ]);
  await page.reload();
  await expect(page.getByText('1 sentence is new or was changed since')).toBeVisible();
  await expect(claim(page, 'A quarter of')).toContainText('Not checked yet');
  await screenIsSound(page);
  await page.getByRole('button', { name: 'Check the newest text' }).click();
  await expect(page.getByText('All clear.')).toBeVisible({ timeout: 60_000 });
  await screenIsSound(page);

  // The citation in the editor opens the same passage.
  await page.goto(`/projects/${project}/chapters/${document}`);
  await cites(page).first().click();
  const dialog = page.getByRole('dialog');
  await dialog.getByText('Does the source say this?').click();
  await expect(dialog).toContainText(
    'Forty percent of the wells in Dodoma were dry after five years.',
  );
  await screenIsSound(page);
  await page.keyboard.press('Escape');
  await expect(dialog).toHaveCount(0);

  // Removing a source that the text cites says so first, and the claim then has a warning.
  await page.goto(`/projects/${project}/references?source=${dry.id}`);
  await expect(page.getByRole('region', { name: 'In your text' })).toContainText(carried);
  await page.getByRole('button', { name: 'Remove this source' }).click();
  await expect(problem(page)).toContainText('Your text cites it in 1 place.');
  await screenIsSound(page);
  await page.getByRole('button', { name: 'Remove the source' }).click();
  await expect(page.getByText('was removed from your library.')).toBeFocused();
  await page.goto(address);
  await expect(claim(page, carried)).toContainText('This source is not in your library any more.');
  expect((await api(page, 'GET', at)).blocks[0].runs[1].cite.id).toBe('a');
});

test('a claim check that stopped says why, and it can start again', async ({ page }) => {
  const { project, place, sections, dry } = await study(page, 'stopped', 'One');
  const cite = { id: 'a', sources: [{ reference_id: dry.id }] };
  await put(page, `${place}/sections/${sections[0]}`, [
    { kind: 'paragraph', runs: [{ text: 'Wells in Dodoma dry up ' }, { text: '(x)', cite }] },
  ]);
  await page.route('**/api/**/claims', async (route) => {
    const got = await (await route.fetch()).json();
    await route.fulfill({ json: { ...got, failed: 'Claude did not answer.' } });
  });
  await page.goto(`/projects/${project}/claims`);
  await expect(page.getByText('The check stopped.')).toBeVisible();
  await expect(page.getByText('Claude did not answer.')).toBeVisible();
  await expect(page.getByRole('button', { name: 'Start the check' })).toBeVisible();
  await screenIsSound(page);
  await page.route('**/api/v1/me/ai', (route) =>
    route.fulfill({ json: { ready: false, used_percent: 100 } }),
  );
  await page.reload();
  await expect(page.getByText('You have used this month’s checks.')).toBeVisible();
  await expect(page.getByRole('button', { name: 'Start the check' })).toHaveCount(0);
});

/** One page with this line on it, as small as a PDF can be. */
function pdf(text: string): Buffer {
  const drawn = `BT /F1 12 Tf 40 700 Td (${text}) Tj ET`;
  const parts = [
    '<< /Type /Catalog /Pages 2 0 R >>',
    '<< /Type /Pages /Kids [3 0 R] /Count 1 >>',
    '<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>',
    `<< /Length ${drawn.length} >>\nstream\n${drawn}\nendstream`,
    '<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>',
  ];
  let file = '%PDF-1.4\n';
  const places = parts.map((part, n) => {
    const at = file.length;
    file += `${n + 1} 0 obj\n${part}\nendobj\n`;
    return `${String(at).padStart(10, '0')} 00000 n \n`;
  });
  const start = file.length;
  file += `xref\n0 6\n0000000000 65535 f \n${places.join('')}`;
  return Buffer.from(`${file}trailer\n<< /Size 6 /Root 1 0 R >>\nstartxref\n${start}\n%%EOF\n`);
}

test('the PDF of a local report is kept with it, and its words carry a claim', async ({
  page,
  isMobile,
}, info) => {
  test.skip(!!isMobile, 'A real virus scan takes most of a minute, so one screen size does it');
  test.setTimeout(480_000);
  const scan = 240_000; // As long as BRAINS itself allows for it on a slow computer.
  const { project, address } = await library(page, 'pdf');
  await page.goto(address);
  await page.getByRole('button', { name: 'Add a source' }).click();
  await page.getByRole('radio', { name: 'Type it in, or send its PDF' }).check();
  await page.getByLabel('What is it?').selectOption('Report');
  await page.getByLabel('Title', { exact: true }).fill('An invented report on village springs');
  await page.getByLabel('An organisation, not a person').check();
  await page.getByLabel('Name of the organisation').fill('Ministry of Tests, Wells and Springs');
  const input = page.locator('input[type=file]');
  await input.setInputFiles({ name: 'x.docx', mimeType: 'x/y', buffer: Buffer.from('x') });
  await page.getByRole('button', { name: 'Add to library' }).click();
  await expect(problem(page)).toContainText('This is not a PDF.');
  const words = 'Nine village springs gave clean water through the whole dry season.';
  await input.setInputFiles({
    name: 'springs.pdf',
    mimeType: 'application/pdf',
    buffer: pdf(words),
  });
  await page.getByRole('button', { name: 'Add to library' }).click();
  await expect(page.getByText('Keep this page open until the PDF is here.')).toBeVisible();
  await expect(page.getByText('The PDF is here. BRAINS reads it')).toBeVisible({ timeout: scan });
  await expect(real(page)).toContainText('Added by you', { timeout: 40_000 });
  await expect(page.getByRole('button', { name: 'Download the PDF' })).toBeVisible();
  await screenIsSound(page);
  await page.screenshot({ path: info.outputPath('report.png'), fullPage: true });

  // It is a source, so it never waits among the chapters.
  const { items } = await api(page, 'GET', `/${project}/references`);
  expect(items[0].details.authors[0]).toMatchObject({
    family: 'Ministry of Tests, Wells and Springs',
    organisation: true,
  });
  const { place, sections } = await newDocument(page, project, 'One');
  await page.goto(`/projects/${project}/chapters`);
  await expect(page.getByRole('link', { name: /My proposal/ })).toBeVisible();
  await page.waitForLoadState('networkidle');
  await expect(page.getByText('is on its way')).toHaveCount(0);

  const cite = { id: 'a', sources: [{ reference_id: items[0].id }] };
  const claimed = 'Nine village springs gave clean water in the dry season';
  await put(page, `${place}/sections/${sections[0]}`, [
    { kind: 'paragraph', runs: [{ text: `${claimed} ` }, { text: '(x)', cite }, { text: '.' }] },
  ]);
  await page.goto(`/projects/${project}/claims`);
  await page.getByRole('button', { name: 'Start the check' }).click();
  await expect(page.getByText('All clear.')).toBeVisible({ timeout: 120_000 });
  await expect(claim(page, claimed)).toContainText('page 1, from the full text');
  await expect(claim(page, claimed).getByRole('blockquote').last()).toHaveText(words);
});
