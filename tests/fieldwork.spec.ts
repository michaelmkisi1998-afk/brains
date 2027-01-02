import { createHash, randomUUID } from 'node:crypto';
import { type APIRequestContext, expect, type Page, request, test } from '@playwright/test';
import sharp from 'sharp';
import { api, enlist, newEmail, newProject, problem, screenIsSound } from './help';
import { becomeOwner, sql } from './hq-help';

test.describe.configure({ timeout: 300_000 });

// Everybody here is invented.
const TITLE = 'Household survey';
const NAME = 'Zuhura Siri';
const ask = (key: string, type: string, label: string, more: object = {}) => ({
  ...{ key, type, label: { en: label } },
  ...more,
});
const FORM = {
  languages: ['en'],
  requires_consent: true,
  consent_text: { en: 'I am from an invented study. You may say no at any time.' },
  sections: [
    {
      title: { en: 'Home' },
      questions: [
        ask('village', 'short_text', 'Which village is this?', { required: true }),
        ask('head', 'short_text', 'Who is the head of the house?', { identifier: true }),
        ask('water', 'single_select', 'Where does the water come from?', {
          options: [
            { value: 'river', label: { en: 'A river' } },
            { value: 'well', label: { en: 'A well' } },
          ],
        }),
        ask('picture', 'image', 'A photo of the water source'),
        ask('people', 'repeat_group', 'People in the house', {
          questions: [
            ask('called', 'short_text', 'What is this person called?', { identifier: true }),
            ask('age', 'integer', 'How old is this person?', { constraints: { min: 0, max: 120 } }),
          ],
        }),
      ],
    },
  ],
};
const FILE = {
  languages: ['en'],
  sections: [
    {
      title: { en: 'File' },
      questions: [
        ask('study_number', 'short_text', 'Study number', { required: true }),
        ask('weight', 'decimal', 'Weight in kilograms'),
      ],
    },
  ],
};
const sha = (data: string | Buffer) => createHash('sha256').update(data).digest('hex');

async function published(
  page: Page,
  project: string,
  title: string,
  definition: object,
  kind = 'questionnaire',
) {
  const { id } = await api(page, 'POST', `/${project}/instruments`, { kind, title });
  const at = `/${project}/instruments/${id}`;
  const { draft } = await api(page, 'PUT', `${at}/draft`, { title, definition }, 1);
  await api(page, 'POST', `${at}/versions/1/publish`, undefined, draft.row_version);
  return id as string;
}

/** A phone, which speaks to BRAINS as the real app will, and has nothing of the researcher. */
class Handset {
  private constructor(
    private at: APIRequestContext,
    private forms: Record<string, string>,
  ) {}

  static async join(code: string) {
    const open = (extraHTTPHeaders = {}) =>
      request.newContext({ baseURL: 'http://localhost:3001', extraHTTPHeaders });
    const body = {
      code,
      phone_secret: sha(randomUUID()),
      platform: 'android',
      app_version: '1.0.0',
    };
    const joined = await (await open()).post('/api/v1/sync/join', { data: body });
    expect(joined.ok(), await joined.text()).toBe(true);
    const at = await open({ authorization: `Bearer ${(await joined.json()).token}` });
    const { forms } = await (await at.get('/api/v1/sync/me')).json();
    return new Handset(
      at,
      Object.fromEntries(forms.map((f: { title: string; id: string }) => [f.title, f.id])),
    );
  }

  async post(path: string, data: object) {
    const got = await this.at.post(`/api/v1/sync/${path}`, { data });
    expect(got.ok(), `${path}: ${got.status()} ${await got.text()}`).toBe(true);
    return got.json();
  }

  /** Sends one record as the text that the phone stored. */
  async send(answers: object, more: { id?: string; form?: string; consent?: boolean | null } = {}) {
    const { id = randomUUID(), form = TITLE, consent = true } = more;
    const times = {
      started_at: '2026-12-30T08:00:00+03:00',
      completed_at: '2026-12-30T08:20:00+03:00',
    };
    const text = JSON.stringify({
      ...{ id, form: this.forms[form], consent, answers, app_version: '1.0.0' },
      ...times,
    });
    const record = { id, sha256: sha(text), text };
    const { results } = await this.post('records', { records: [record] });
    return { ...record, answer: results[0] };
  }

  async photo(record: { id: string; sha256: string }, key: string, data: Buffer) {
    const name = {
      ...{ record_id: record.id, record_sha256: record.sha256 },
      ...{ question_key: key, sha256: sha(data) },
    };
    const { upload } = await this.post('media', { ...name, type: 'jpeg', bytes: data.length });
    const put = await fetch(upload.url, { method: 'PUT', body: new Uint8Array(data) });
    expect(put.ok).toBe(true);
    await this.post('media/confirm', name);
  }
}

/** An operator with this form, and a phone, made without the screens. */
async function fielded(page: Page, project: string, ...forms: string[]) {
  const { id } = await api(page, 'POST', `/${project}/operators`, { name: 'Juma Shamba' });
  for (const instrument_id of forms)
    await api(page, 'POST', `/${project}/operators/${id}/forms`, { instrument_id, number: 1 });
  const { code } = await api(page, 'POST', `/${project}/operators/${id}/code`);
  return { id: id as string, phone: await Handset.join(code) };
}
const home = (village: string, more: object = {}) => ({
  ...{ village, head: NAME, water: 'well' },
  ...{ people: [{ called: 'Neema Siri', age: 34 }, { age: 6 }] },
  ...more,
});
const link = (page: Page, name: RegExp) =>
  page.getByRole('link', { name }).filter({ visible: true }).first();
const file = (id: string) => `Record ${id.slice(-6).toUpperCase()}`;

test('an operator joins with a code, and what the phone sends is counted and reviewed', async ({
  page,
}, info) => {
  await enlist(page, newEmail('field'));
  const project = await newProject(page);
  const shot = (name: string) =>
    page.screenshot({ path: info.outputPath(`${name}.png`), fullPage: true });
  await page.goto(`/projects/${project}`);
  await link(page, /Loadout/).click();
  await link(page, /Deployment/).click();
  await expect(page.getByRole('heading', { name: 'Deployment', level: 1 })).toBeVisible();
  await expect(page.getByText('No field team yet.')).toBeVisible();
  await expect(page.getByText('You have no published form yet')).toBeVisible();
  await screenIsSound(page);
  await published(page, project, TITLE, FORM);
  await page.reload();

  // What was typed stays when BRAINS cannot be reached.
  await page.getByRole('button', { name: /Add operator/ }).click();
  await page.getByRole('button', { name: /Save this operator/ }).click();
  await expect(problem(page)).toContainText('Enter a name.');
  await page.getByLabel('Name of the operator').fill('Juma Shamba');
  await page.route('**/operators', (route) => route.abort());
  await page.getByRole('button', { name: /Save this operator/ }).click();
  await expect(problem(page)).toContainText('Comms down.');
  await expect(page.getByLabel('Name of the operator')).toHaveValue('Juma Shamba');
  await screenIsSound(page);
  await shot('add');
  await page.unroute('**/operators');
  await page.getByRole('button', { name: /Save this operator/ }).click();
  await expect(page.getByRole('heading', { name: 'Juma Shamba', level: 1 })).toBeVisible();
  await expect(page.getByText('Operator 1')).toBeVisible();
  const operator = page.url();

  // A form with a goal.
  await page.getByRole('button', { name: /Give a form/ }).click();
  await page.getByLabel('Form', { exact: true }).selectOption(TITLE);
  await page.getByLabel(/How many records do you want/).fill('ten');
  await page.getByRole('button', { name: /Give this form/ }).click();
  await expect(problem(page)).toContainText('Write a whole number from 1 to 1,000,000');
  await page.getByLabel(/How many records do you want/).fill('10');
  await screenIsSound(page);
  await shot('give');
  await page.getByRole('button', { name: /Give this form/ }).click();
  await expect(page.getByText(`“${TITLE}” is given.`)).toBeFocused();
  await expect(page.getByText('0 of 10 records received')).toBeVisible();

  // A code to read out, for one phone.
  await page.getByRole('button', { name: /Make a join code/ }).click();
  const code = (await page.getByText(/^[A-Z2-9]{5}-[A-Z2-9]{5}$/).textContent()) ?? '';
  await expect(page.getByText('It works for one phone, until')).toBeVisible();
  await expect(page.getByText('We cannot show it again.')).toBeVisible();
  await screenIsSound(page);
  await shot('code');
  const phone = await Handset.join(code.toLowerCase().replace('-', ' '));
  await page.reload();
  await expect(page.getByText('Android phone, app 1.0.0')).toBeVisible();
  await expect(page.getByText(code)).toHaveCount(0);
  await expect(page.getByText('In the field')).toBeVisible();

  // Four records: a clean one, one with faults, a refusal, and one that comes twice.
  const picture = await sharp({
    create: { width: 40, height: 30, channels: 3, background: '#446688' },
  })
    .jpeg()
    .toBuffer();
  const clean = await phone.send(home('Mvumi', { picture: sha(picture) }));
  await phone.photo(clean, 'picture', picture);
  const faulty = await phone.send({ head: NAME, people: [{ age: 34 }, { age: 134 }], pet: 'dog' });
  await phone.send({}, { consent: false });
  const twice = await phone.send(home('Kondoa'));
  const second = await phone.send(home('Kongwa', { water: 'river' }), { id: twice.id });
  expect(second.answer.status).toBe('conflict');

  await link(page, /All operators/).click();
  await expect(page.getByText(`${TITLE}: 4 of 10`)).toBeVisible();
  await expect(
    page.getByText(/4 records in the last 30 days\. The most on one day: 4/),
  ).toBeVisible();
  const days = page.getByRole('slider', { name: 'Records received per day' });
  await expect(days).toHaveAttribute('aria-valuetext', /: 4 records$/);
  await days.press('ArrowLeft');
  await expect(days).toHaveAttribute('aria-valuetext', /: 0 records$/);
  await days.press('End');
  await page.getByText('The same numbers in a table').click();
  await expect(page.getByRole('row').filter({ hasText: /^\d+ \w+ \d{4}\s*4$/ })).toBeVisible();
  await screenIsSound(page);
  await page.getByText('The same numbers in a table').click();
  await shot('team');
  await page.getByLabel('Days').selectOption('Last 90 days');
  await expect(page.getByText('4 records in the last 90 days.')).toBeVisible();
  await shot('days-90');

  // The list, and its filters, which stay in the address.
  await page.getByRole('link', { name: `See the records of ${TITLE}` }).click();
  const rows = page.getByRole('link', { name: /^Record [0-9A-F]{6}$/ });
  await expect(rows).toHaveCount(5);
  await expect(page.getByText('Refused consent')).toBeVisible();
  await screenIsSound(page);
  await shot('records');
  await page.getByLabel('State').selectOption('Flagged');
  await expect(page.getByText('No record fits these filters.')).toBeVisible();
  await page.getByRole('button', { name: 'Clear filters' }).click();
  await page.getByLabel('State').selectOption('To review');
  await expect(rows).toHaveCount(1);
  await page.reload();
  await expect(rows).toHaveCount(1);

  // Faults in plain words, and a decision that needs a reason.
  await rows.click();
  await expect(page.getByRole('heading', { name: file(faulty.id) })).toBeVisible();
  await expect(page.getByText('An answer is required, and there is none.')).toBeVisible();
  await expect(page.getByText('How old is this person? (number 2)')).toBeVisible();
  await expect(
    page.getByText('It had answers to questions that this form does not have.'),
  ).toBeVisible();
  await expect(page.getByText(NAME)).toHaveCount(0);
  await screenIsSound(page);
  await shot('record-faults');
  await page.getByRole('button', { name: /Log the decision/ }).click();
  await expect(problem(page)).toContainText('Choose what to do with this record.');
  await page.getByLabel(/^Flag/).check();
  await page.getByLabel('Reason').fill('The age cannot be right.');
  await page.route('**/review', (route) => route.abort());
  await page.getByRole('button', { name: /Log the decision/ }).click();
  await expect(problem(page)).toContainText('Comms down.');
  await expect(page.getByLabel('Reason')).toHaveValue('The age cannot be right.');
  await page.unroute('**/review');
  await page.getByRole('button', { name: /Log the decision/ }).click();
  await expect(page.getByText('Secured. Flagged.')).toBeFocused();
  await expect(page.getByRole('listitem').getByText('The age cannot be right.')).toBeVisible();

  // Two copies: what differs is marked, and one of them is chosen.
  await page.goto(`/projects/${project}/fieldwork/records/${twice.id}`);
  await expect(page.getByText('BRAINS has 2 copies of this record')).toBeVisible();
  await expect(page.getByRole('button', { name: /Log the decision/ })).toHaveCount(0);
  await link(page, /Compare the copies/).click();
  await expect(page.getByText('2 differences between these two copies.')).toBeVisible();
  await expect(page.getByText('Kondoa')).toBeVisible();
  await expect(page.getByText('Kongwa')).toBeVisible();
  await expect(page.getByText('Names are hidden, so BRAINS cannot say here')).toBeVisible();
  await screenIsSound(page);
  await shot('copies');
  await page.getByLabel('Show only what differs').check();
  await expect(page.getByText('How old is this person?')).toHaveCount(0);
  await page.getByRole('button', { name: /Set the others aside/ }).click();
  await expect(problem(page)).toContainText('Choose a copy.');
  await page.getByLabel('Keep copy 2').check();
  await page.getByLabel('Reason').fill('Juma put the village right.');
  // A copy that comes at this moment is shown before anything is set aside.
  await phone.send(home('Bahi'), { id: twice.id });
  await page.getByRole('button', { name: /Set the others aside/ }).click();
  await expect(problem(page)).toContainText('Another copy arrived while you were looking');
  await expect(page.getByLabel('Keep copy 3')).toBeVisible();
  await expect(page.getByLabel('Keep copy 2')).toBeChecked();
  await expect(page.getByLabel('Reason')).toHaveValue('Juma put the village right.');
  await screenIsSound(page);
  await shot('another-copy');
  await page.getByRole('button', { name: /Set the others aside/ }).click();
  await expect(page.getByText('This copy counts now')).toBeFocused();
  await expect(page.getByText('Accepted')).toBeVisible();
  await page.getByRole('link', { name: 'Open copy 3' }).click();
  await expect(page.getByText('This copy does not count.')).toBeVisible();

  // The end of an operator's work.
  await page.goto(operator);
  await expect(page.getByText('4 of 10 records received')).toBeVisible();
  await page.getByRole('button', { name: /Cut off: Android phone/ }).click();
  await expect(page.getByRole('button', { name: 'Keep it connected' })).toBeFocused();
  await screenIsSound(page);
  await page.getByRole('button', { name: /Stop this phone/ }).click();
  await expect(page.getByText('This phone is cut off.')).toBeFocused();
  await page.getByRole('button', { name: /Stand down operator/ }).click();
  await expect(page.getByRole('dialog')).toContainText('can still arrive for 14 days');
  await shot('stand-down');
  await page
    .getByRole('dialog')
    .getByRole('button', { name: /Remove access/ })
    .click();
  await expect(
    page.getByText(/^Stood down\. Finished records can still arrive until/),
  ).toBeFocused();
  await expect(page.getByRole('button', { name: /Give a form|Make a join code/ })).toHaveCount(0);
  await screenIsSound(page);
  await shot('operator');
  const late = await phone.send(home('Bahi'));
  await page.getByRole('button', { name: /Bring back/ }).click();
  await expect(page.getByText('This operator is back')).toBeFocused();
  await page.goto(`/projects/${project}/fieldwork/records/${late.id}`);
  await expect(page.getByText('This record arrived after the operator')).toBeVisible();
});

test('names stay hidden until they are asked for, and leave nothing behind', async ({
  page,
}, info) => {
  await enlist(page, newEmail('names'));
  const project = await newProject(page);
  const survey = await published(page, project, TITLE, FORM);
  const files = await published(page, project, 'Patient files', FILE, 'record_extraction');
  const { phone } = await fielded(page, project, survey, files);
  const picture = await sharp({
    create: { width: 40, height: 30, channels: 3, background: '#884422' },
  })
    .jpeg()
    .toBuffer();
  const one = await phone.send(home('Mvumi', { picture: sha(picture) }));
  await phone.photo(one, 'picture', picture);
  const opened: string[] = [];
  page.on('request', (r) => r.url().endsWith('/identity') && opened.push(r.url()));
  const told: string[] = [];
  page.on('console', (m) => told.push(m.text()));
  await expect(async () => {
    const { media } = await api(page, 'GET', `/${project}/records/${one.id}`);
    expect(media[0].state).toBe('arrived');
  }).toPass({ timeout: 120_000 });

  await page.goto(`/projects/${project}/fieldwork/records/${one.id}`);
  await expect(page.getByText('Mvumi')).toBeVisible();
  await expect(page.getByText('A well')).toBeVisible();
  await expect(page.getByText('Hidden, because it shows who the person is')).toHaveCount(3);
  await expect(page.getByText('that is written down: who looked')).toBeVisible();
  await screenIsSound(page);
  await page.screenshot({ path: info.outputPath('record.png'), fullPage: true });
  expect(opened).toEqual([]);
  const saving = page.waitForEvent('download');
  await page.getByRole('button', { name: 'Download: A photo of the water source' }).click();
  expect((await saving).suggestedFilename()).toContain('picture');

  await page.getByRole('button', { name: 'Open the names' }).click();
  await expect(page.getByText(NAME)).toBeVisible();
  await expect(page.getByText('Neema Siri')).toBeVisible();
  await screenIsSound(page);
  await page.screenshot({ path: info.outputPath('names.png'), fullPage: true });
  expect(opened).toHaveLength(1);
  const kept = await page.evaluate(async () => {
    const found = [JSON.stringify(localStorage), JSON.stringify(sessionStorage), location.href];
    for (const { name = '' } of await indexedDB.databases()) {
      const db = await new Promise<IDBDatabase>((done) => {
        const ask = indexedDB.open(name);
        ask.onsuccess = () => done(ask.result);
      });
      for (const store of db.objectStoreNames) {
        const all = await new Promise<unknown[]>((done) => {
          const ask = db.transaction(store).objectStore(store).getAll();
          ask.onsuccess = () => done(ask.result);
        });
        found.push(JSON.stringify(all));
      }
      db.close();
    }
    for (const name of await caches.keys()) found.push(name);
    return found.join(' ');
  });
  expect(kept).not.toMatch(/Siri/);
  expect(told.join(' ')).not.toMatch(/Siri/);
  // They go with the page, and coming back does not bring them.
  await link(page, /All records/).click();
  await expect(page.getByRole('heading', { name: 'Field reports' })).toBeVisible();
  await page.goBack();
  await expect(page.getByText('Mvumi')).toBeVisible();
  await expect(page.getByText(NAME)).toHaveCount(0);
  await page.getByRole('button', { name: 'Open the names' }).click();
  await expect(page.getByText(NAME)).toBeVisible();
  await page.getByRole('button', { name: 'Hide the names' }).click();
  await expect(page.getByText(NAME)).toHaveCount(0);
  expect(opened).toHaveLength(2);

  // Two files of one patient lead to each other.
  const first = await phone.send(
    { study_number: '007', weight: 61.5 },
    { form: 'Patient files', consent: null },
  );
  const other = await phone.send(
    { study_number: '007', weight: 16.5 },
    { form: 'Patient files', consent: null },
  );
  await page.goto(`/projects/${project}/fieldwork/records/${first.id}`);
  await expect(page.getByRole('heading', { name: 'Study number 007' })).toBeVisible();
  await expect(page.getByText('61.5')).toBeVisible();
  await page.getByRole('link', { name: 'Open the other record' }).click();
  await expect(page).toHaveURL(new RegExp(other.id));
  await expect(page.getByText('16.5')).toBeVisible();
});

test('records are exported, with a warning before names go into a file', async ({ page }, info) => {
  await enlist(page, newEmail('extract'));
  const project = await newProject(page);
  const survey = await published(page, project, TITLE, FORM);
  const { phone } = await fielded(page, project, survey);
  await phone.send(home('Mvumi'));
  await phone.send({}, { consent: false });
  await page.goto(`/projects/${project}/fieldwork`);
  await link(page, /Extract records/).click();
  await expect(page.getByText('No exports yet.')).toBeVisible();
  await expect(page.getByLabel(/^Excel/)).toBeChecked();
  await expect(page.getByText('Recommended if you use Excel.')).toBeVisible();
  await screenIsSound(page);
  await page.screenshot({ path: info.outputPath('make.png'), fullPage: true });

  await page.getByRole('button', { name: /Make this file/ }).click();
  await expect(page.getByText('The file is being made.')).toBeFocused();
  await expect(page.getByText('Extraction complete. Your file is ready.')).toBeVisible({
    timeout: 90_000,
  });
  await expect(page.getByText('1 record in the file.')).toBeVisible();
  await expect(page.getByText('1 refusal left out.')).toBeVisible();
  await expect(
    page.getByText('2 columns left out, because they show who a person is.'),
  ).toBeVisible();
  const saving = page.waitForEvent('download');
  await page.getByRole('button', { name: /^Download, Household survey/ }).click();
  expect((await saving).suggestedFilename()).toMatch(/\.xlsx$/);

  await page.getByLabel(/^CSV/).check();
  await page.getByLabel(/^Also the answers that show who/).check();
  await expect(page.getByText('This file will show who your respondents are.')).toBeVisible();
  await page.getByRole('button', { name: /Make this file/ }).click();
  await expect(problem(page)).toContainText('Confirm that you will keep the file safe');
  await screenIsSound(page);
  await page.screenshot({ path: info.outputPath('names-warning.png'), fullPage: true });
  await page.getByLabel('I need the names, and I will keep this file safe').check();
  await page.getByRole('button', { name: /Make this file/ }).click();
  await expect(page.getByText('Extraction complete. Your file is ready.')).toHaveCount(2, {
    timeout: 90_000,
  });
  await expect(page.getByText('This download is written down.')).toBeVisible();
  await expect(page.getByLabel(/^Also the answers that show who/)).not.toBeChecked();

  // A file that could not be made says why. The database lets nobody change a finished one, so the
  // answer is changed on its way to the page.
  await page.route('**/record-exports', async (route) => {
    const response = await route.fetch();
    const { items } = await response.json();
    const error = 'These are too many records for one file.';
    await route.fulfill({
      response,
      json: { items: [{ ...items[0], status: 'failed', error }, ...items.slice(1)] },
    });
  });
  await page.reload();
  await expect(page.getByText('This file could not be made.')).toBeVisible();
  await expect(page.getByText('These are too many records for one file.')).toBeVisible();
  await screenIsSound(page);
  await page.screenshot({ path: info.outputPath('exports.png'), fullPage: true });
});

test('@alone the owner looks at field work, changes nothing and sees no names', async ({
  page,
  browser,
  isMobile,
}, info) => {
  test.skip(!!isMobile, 'This test makes its own window as narrow as a phone');
  const theirs = await (await browser.newContext()).newPage();
  const email = newEmail('looked-at');
  await enlist(theirs, email, 'Neema Mfano');
  const project = await newProject(theirs, 'Rain in Kondoa');
  const survey = await published(theirs, project, TITLE, FORM);
  const { id: operator, phone } = await fielded(theirs, project, survey);
  const one = await phone.send(home('Mvumi'));
  await phone.send(home('Kongwa'), { id: one.id });
  for (const identifying of [false, true])
    await api(theirs, 'POST', `/${project}/record-exports`, {
      form: survey,
      format: 'csv',
      identifying,
    });
  await expect(async () => {
    const { items } = await api(theirs, 'GET', `/${project}/record-exports`);
    expect(items.map((x: { status: string }) => x.status)).toEqual(['ready', 'ready']);
  }).toPass({ timeout: 90_000 });

  await becomeOwner(page);
  try {
    const both = async (name: string) => {
      for (const [size, viewport] of Object.entries({
        desktop: { width: 1280, height: 720 },
        phone: { width: 360, height: 740 },
      })) {
        await page.setViewportSize(viewport);
        await screenIsSound(page);
        await page.screenshot({ path: info.outputPath(`${name}-${size}.png`), fullPage: true });
      }
      await page.setViewportSize({ width: 1280, height: 720 });
    };
    // HQ: the operator is known as one, with the study, and without what an operator has not.
    await page.goto('/admin/people');
    await page.getByRole('radio', { name: 'Operators' }).check();
    await page.getByLabel('Search').fill('Juma Shamba');
    const mine = page.getByRole('row').filter({ hasText: 'Collects data for Rain in Kondoa' });
    await expect(mine).toBeVisible();
    await both('hq-operators');
    await mine.getByRole('link').click();
    await expect(page.getByRole('heading', { name: 'Juma Shamba' })).toBeVisible();
    await expect(page.getByText('An operator has no password, email or browser')).toBeVisible();
    await expect(page.getByRole('link', { name: 'Neema Mfano' })).toBeVisible();
    await expect(
      page.getByRole('button', { name: /Sign out everywhere|password reset|Make admin/ }),
    ).toHaveCount(0);
    await expect(page.getByRole('button', { name: 'Ban' })).toBeVisible();
    await both('hq-operator');

    const wrote: string[] = [];
    page.on('request', (r) => r.method() !== 'GET' && wrote.push(`${r.method()} ${r.url()}`));
    const refused: string[] = [];
    page.on('response', (r) => r.status() >= 400 && refused.push(`${r.status()} ${r.url()}`));
    await page.getByRole('link', { name: 'Rain in Kondoa' }).click();
    await expect(page.getByText('You are looking. Nothing can be changed.')).toBeVisible();
    const root = `/projects/look~${project}/fieldwork`;
    const buttons = page.locator('main').getByRole('button');
    await page.goto(root);
    await expect(page.getByText(`${TITLE}: 1`)).toBeVisible();
    await expect(buttons).toHaveCount(0);
    await both('look-team');
    await page.goto(`${root}/operators/${operator}`);
    await expect(page.getByText('1 record received')).toBeVisible();
    await expect(page.getByText('Phones that joined')).toHaveCount(0);
    await expect(buttons).toHaveCount(0);
    await both('look-operator');
    await page.goto(`${root}/records`);
    await expect(page.getByRole('link', { name: /^Record / })).toHaveCount(2);
    await both('look-records');
    await page.goto(`${root}/records/${one.id}`);
    await expect(page.getByText('Mvumi')).toBeVisible();
    await expect(page.getByText('stay hidden in this view')).toBeVisible();
    await expect(page.getByText(/Siri/)).toHaveCount(0);
    await expect(buttons).toHaveCount(0);
    await expect(page.getByRole('textbox')).toHaveCount(0);
    await both('look-record');
    await page.goto(`${root}/records/${one.id}/copies`);
    await expect(page.getByText('Kongwa')).toBeVisible();
    await expect(buttons).toHaveCount(0);
    await both('look-copies');
    await page.goto(`${root}/exports`);
    await expect(page.getByText('This file has names, so it cannot be opened')).toBeVisible();
    await expect(buttons).toHaveCount(1);
    await both('look-exports');
    expect(wrote).toEqual([]);
    expect(refused).toEqual([]);
  } finally {
    // The other tests of HQ need the place of the one owner, and look for that name.
    sql(
      "UPDATE users SET is_owner = false, is_admin = false, full_name = 'Once in charge' WHERE is_owner",
    );
    await theirs.context().close();
  }
});
