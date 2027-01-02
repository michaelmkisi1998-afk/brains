import { type BrowserContext, expect, type Page, test } from '@playwright/test';
import {
  addSource,
  api,
  documentOf,
  enlist,
  newDocument,
  newEmail,
  newProject,
  PASSWORD,
  problem,
  runRecon,
  screenIsSound,
  write,
} from './help';
import { becomeOwner, freshCode, givePassword, sql } from './hq-help';

// There can be only one owner, and the switches change BRAINS for everyone. So these tests share
// one owner, run in this order, and nothing else runs beside them (see scripts/e2e.mjs).
test.describe.configure({ mode: 'serial', timeout: 120_000 });
test.skip(({ isMobile }) => !!isMobile, 'These tests make their own window as narrow as a phone');

let owners: BrowserContext;
let page: Page;
let owner: Awaited<ReturnType<typeof becomeOwner>>;
const NAME = 'Juma Mfano';
const juma = newEmail('juma');

test.beforeAll(async ({ browser }) => {
  owners = await browser.newContext();
  page = await owners.newPage();
  owner = await becomeOwner(page);
});
test.afterAll(() => owners?.close());

const DESKTOP = { width: 1280, height: 720 };
/** Sound on a computer and on a phone, with a picture of each to look at. */
async function bothSizes(at: Page, name: string, path: (name: string) => string) {
  for (const [size, viewport] of Object.entries({
    desktop: DESKTOP,
    phone: { width: 360, height: 740 },
  })) {
    await at.setViewportSize(viewport);
    await screenIsSound(at);
    await at.screenshot({ path: path(`${name}-${size}.png`), fullPage: true });
  }
  await at.setViewportSize(DESKTOP);
}
const open = async (part: string, title: string) => {
  await page.goto(`/admin${part}`);
  await expect(page.getByRole('heading', { name: title, level: 1 })).toBeVisible();
};
const box = () => page.getByRole('dialog');
/** Gives a new code and presses the button that names the action. */
async function confirm(button: string) {
  await box().getByLabel('Security code').fill(freshCode(owner.secret));
  await box().getByRole('button', { name: button }).click();
  await expect(box()).toBeHidden();
}
async function findJuma() {
  await open('/people', 'Personnel');
  await page.getByLabel('Search').fill(juma);
  await page.getByRole('link', { name: NAME }).click();
  await expect(page.getByRole('heading', { name: NAME })).toBeVisible();
}
async function visitor(use: (theirs: Page) => Promise<void>) {
  const context = await owners.browser()?.newContext();
  if (!context) throw new Error('No browser');
  try {
    await use(await context.newPage());
  } finally {
    await context.close();
  }
}

test('@alone every part of HQ is sound, by keyboard too', async ({ browser: _ }, info) => {
  test.setTimeout(300_000);
  // Something to show: a job that failed, one that nobody took up, and a fault.
  sql(`
    INSERT INTO jobs (id, kind, queue, status, attempts, error_detail, created_at, finished_at)
      VALUES (uuidv7(), 'purge_accounts', 'slow', 'failed', 3, 'It took too long', now(), now()),
             (uuidv7(), 'made_up_job', 'quick', 'queued', 0, NULL, now() - interval '1 hour', NULL);
    INSERT INTO error_events (id, source, error_type, message, fingerprint)
      VALUES (uuidv7(), 'api', 'ValueError', 'A made-up fault', 'x')`);
  await page.getByRole('link', { name: /HQ/ }).click();
  await expect(page.getByRole('heading', { name: 'Sitrep' })).toBeVisible();
  await expect(page.getByText('1 job has waited more than 15 minutes')).toBeVisible();
  await expect(page).toHaveTitle('What needs you · BRAINS');
  const parts = {
    '': 'Sitrep',
    '/people': 'Personnel',
    '/logins': 'Every login',
    '/invitations': 'Invitations',
    '/switches': 'Switchboard',
    '/tips': 'Tips',
    '/announcements': 'Broadcast',
    '/support': 'Support',
    '/rulebook': 'Rulebook',
    '/supply': 'Supply',
    '/engine': 'Engine room',
    '/logbook': 'Logbook',
  };
  for (const [part, title] of Object.entries(parts)) {
    await open(part, title);
    await expect(page.locator('main .late')).toHaveCount(0);
    await bothSizes(page, `hq-${title.toLowerCase().replace(' ', '-')}`, (f) => info.outputPath(f));
  }
  await open('/engine', 'Engine room');
  await expect(page.getByText('Backups are not set up yet')).toBeVisible();
  await expect(page.getByText('A made-up fault')).toBeVisible();
  const failed = page.getByRole('listitem').filter({ hasText: 'It took too long' });
  await failed.getByRole('button', { name: /Try again/ }).click();
  await expect(page.getByText('The job is waiting to run again.')).toBeFocused();
  await expect(failed).toHaveCount(0);
  const stuck = page.getByRole('listitem').filter({ hasText: 'made_up_job' });
  await stuck.getByRole('button', { name: /Cancel this job/ }).click();
  await expect(page.getByText('The job is cancelled.')).toBeFocused();
  await expect(stuck).toHaveCount(0);

  // On a phone the menu is folded, and folds again after a choice.
  await page.setViewportSize({ width: 360, height: 740 });
  await page.reload();
  const menu = page.getByRole('navigation', { name: 'HQ menu' });
  await expect(menu.getByRole('link', { name: /Logbook/ })).toBeHidden();
  await menu.locator('summary').focus();
  await page.keyboard.press('Enter');
  await menu.getByRole('link', { name: /Logbook/ }).focus();
  await page.keyboard.press('Enter');
  await expect(page.getByRole('heading', { name: 'Logbook' })).toBeVisible();
  await expect(menu.getByRole('link', { name: /Logbook/ })).toBeHidden();
  await page.setViewportSize(DESKTOP);
});

test('@alone logins show within ten seconds, right and wrong', async () => {
  await open('/logins', 'Every login');
  await visitor(async (theirs) => {
    await enlist(theirs, juma, NAME);
    await theirs.goto('/admin/logins');
    await expect(theirs.getByRole('heading', { name: 'Position not found' })).toBeVisible();
    await expect(theirs.getByRole('link', { name: /HQ/ })).toHaveCount(0);
    await theirs.getByRole('button', { name: /Sign off/ }).click();
    await theirs.getByLabel('Call sign').fill(juma);
    await theirs.getByLabel('Access code').fill('a wrong password');
    await theirs.getByRole('button', { name: 'Sign in' }).click();
    await expect(problem(theirs)).toContainText('The email or password is not right');
  });
  // Without touching the page.
  const his = page.getByRole('row').filter({ hasText: juma });
  await expect(his.filter({ hasText: 'Wrong password' })).toBeVisible({ timeout: 11_000 });
  await expect(his.filter({ hasText: 'Signed in' })).toBeVisible();
  await expect(page.locator('main')).not.toContainText('a wrong password');
  await page.getByRole('radio', { name: 'Failed' }).check();
  await expect(his).toHaveCount(1);
  await page.getByLabel('Search').fill('nobody at all');
  await expect(page.getByText('Nothing found for “nobody at all”.')).toBeVisible();
});

test('@alone ban, undo, remove and bring back', async ({ browser: _ }, info) => {
  await visitor(async (theirs) => {
    await theirs.goto('/sign-in');
    await givePassword(theirs, juma);
    await expect(theirs).toHaveURL('/home');
    await newProject(theirs, 'Wells of Mwanza');

    await findJuma();
    await page.getByRole('button', { name: 'Ban', exact: true }).click();
    await expect(box().getByRole('button', { name: 'Cancel' })).toBeFocused();
    await box().getByRole('button', { name: 'Ban this person' }).click();
    await expect(box().getByRole('alert')).toContainText('Write a reason');
    await expect(box().getByRole('alert')).toContainText('Enter the code.');
    await bothSizes(page, 'ban', (f) => info.outputPath(f));
    await box().getByLabel('Reason', { exact: true }).fill('Shared the account');
    await box().getByLabel('Show this reason to the person').check();
    await box().getByLabel('Security code').fill('000000');
    await box().getByRole('button', { name: 'Ban this person' }).click();
    await expect(box().getByRole('alert')).toContainText('That code is not right');
    await expect(box().getByLabel('Reason', { exact: true })).toHaveValue('Shared the account');
    await confirm('Ban this person');
    await expect(page.getByText('Banned, and signed out on every device.')).toBeFocused();
    await bothSizes(page, 'banned', (f) => info.outputPath(f));

    await theirs.reload();
    await expect(theirs).toHaveURL('/sign-in');
    await givePassword(theirs, juma);
    await expect(problem(theirs)).toContainText('This account is banned');
    await expect(problem(theirs)).toContainText('Reason: Shared the account. Contact');
    await expect(problem(theirs)).toContainText('Contact BRAINS support.');
    await bothSizes(theirs, 'told-banned', (f) => info.outputPath(f));
    await theirs.goto('/sign-up');
    await theirs.getByLabel('Your name').fill('Another');
    await theirs.getByLabel('Call sign').fill(newEmail('another'));
    await theirs.getByLabel('New access code').fill(PASSWORD);
    await theirs.getByRole('button', { name: 'Create account' }).click();
    await expect(problem(theirs)).toContainText('New accounts cannot be made on this device');

    await page.getByRole('button', { name: 'Remove', exact: true }).click();
    await expect(box()).toContainText('Removing also ends the ban.');
    await box().getByRole('button', { name: 'Cancel' }).click();
    await page.getByRole('button', { name: /Undo the ban/ }).click();
    await expect(page.getByText('The ban is undone.')).toBeFocused();
    await theirs.goto('/sign-in');
    await givePassword(theirs, juma);
    await expect(theirs.getByRole('link', { name: /Wells of Mwanza/ })).toBeVisible();

    await page.getByRole('button', { name: 'Sign out everywhere' }).click();
    await expect(page.getByText('Signed out on every device.')).toBeVisible();
    await theirs.reload();
    await expect(theirs).toHaveURL('/sign-in');
  });

  await page.getByRole('button', { name: 'Send a password reset' }).click();
  await expect(page.getByText('A link to set a new password is on its way')).toBeVisible();

  await page.getByRole('button', { name: 'Remove', exact: true }).click();
  await expect(box()).toContainText('The account and 1 project are hidden now');
  await expect(box()).not.toContainText('Removing also ends the ban.');
  await box().getByLabel(`Type “${NAME}” to go on`).fill('Somebody Else');
  await box().getByLabel('Reason', { exact: true }).fill('He asked for it');
  await box().getByLabel('Security code').fill(freshCode(owner.secret));
  await box().getByRole('button', { name: 'Remove this account' }).click();
  await expect(box().getByRole('alert')).toContainText('The name does not match');
  await bothSizes(page, 'remove', (f) => info.outputPath(f));
  await box().getByLabel(`Type “${NAME}” to go on`).fill(NAME);
  await confirm('Remove this account');
  await expect(page.getByText('Deleted forever')).toBeVisible();
  await expect(page.getByRole('button', { name: 'Ban', exact: true })).toHaveCount(0);
  await open('/people?status=removed', 'Personnel');
  await page.getByRole('link', { name: NAME }).click();
  await page.getByRole('button', { name: /Bring the account back/ }).click();
  await expect(page.getByText('The account is back')).toBeFocused();

  // Nobody becomes an admin without two-step sign-in, and the server says why.
  await page.getByRole('button', { name: 'Make admin' }).click();
  await box().getByLabel('Security code').fill(freshCode(owner.secret));
  await box().getByRole('button', { name: 'Make admin' }).click();
  await expect(box().getByRole('alert')).toContainText('turn on two-step sign-in first');
  await page.keyboard.press('Escape');
  await expect(box()).toBeHidden();
  await expect(page.getByRole('button', { name: 'Make admin' })).toBeFocused();

  await open('/logbook', 'Logbook');
  const line = (text: string) => page.getByRole('listitem').filter({ hasText: text }).first();
  await expect(line('Removed an account')).toContainText('Reason: He asked for it');
  await expect(line('Undid a ban')).toContainText(NAME);
  await bothSizes(page, 'logbook-full', (f) => info.outputPath(f));
});

test('@alone an admin sees no control that only the owner has', async ({ browser: _ }, info) => {
  await visitor(async (theirs) => {
    await theirs.goto('/sign-in');
    await givePassword(theirs, juma);
    await expect(theirs).toHaveURL('/home');
    // Two-step sign-in itself is proved elsewhere. The key is the owner's own, never used here.
    sql(
      `UPDATE users SET totp_secret_enc = 'x', totp_on_at = now() WHERE email = '${juma}'; ` +
        `UPDATE sessions SET two_step_at = now() WHERE user_id = (SELECT id FROM users WHERE email = '${juma}')`,
    );
    await findJuma();
    await page.getByRole('button', { name: 'Make admin' }).click();
    await confirm('Make admin');
    await expect(page.getByText('This person is an admin now.')).toBeFocused();

    await theirs.goto('/admin/switches');
    await expect(theirs.getByText('Only the owner can change this.')).toBeVisible();
    await expect(theirs.locator('main li').getByRole('button')).toHaveCount(0);
    await theirs.goto('/admin/people');
    await theirs.getByRole('link', { name: 'Test Owner' }).click();
    await expect(theirs.getByText('The owner’s account cannot be changed here.')).toBeVisible();
    await expect(theirs.getByRole('heading', { name: 'Projects' })).toHaveCount(0);
    await expect(theirs.getByRole('button', { name: /Ban|Remove|admin/i })).toHaveCount(0);
    await theirs.screenshot({ path: info.outputPath('admin-sees-owner.png'), fullPage: true });

    await page.getByRole('button', { name: 'End admin' }).click();
    await confirm('End admin');
    await theirs.reload();
    await expect(theirs.getByRole('heading', { name: 'Position not found' })).toBeVisible();
  });
});

test('@alone look at a project, and nothing but reading leaves the page', async ({
  browser: _,
}, info) => {
  test.setTimeout(300_000);
  const email = newEmail('looked-at');
  let [document_, solution, source, form] = ['', '', '', ''];
  await visitor(async (theirs) => {
    await enlist(theirs, email, 'Neema Mfano');
    const project = await newProject(theirs, 'Rain in Kondoa');
    const { place, sections } = await newDocument(theirs, project, 'Introduction', 'Methods');
    const at = `${place}/sections/${sections[0]}`;
    const { row_version } = await api(theirs, 'GET', at);
    source = (await addSource(theirs, project)).id;
    const survey = { kind: 'questionnaire', title: 'Rain survey' };
    form = (await api(theirs, 'POST', `/${project}/instruments`, survey)).id;
    const asked = { key: 'rain', type: 'yes_no', label: { en: 'Did it rain?' } };
    const definition = {
      languages: ['en'],
      sections: [{ title: { en: 'Rain' }, questions: [asked] }],
    };
    const instrument = `/${project}/instruments/${form}`;
    const { draft } = await api(
      theirs,
      'PUT',
      `${instrument}/draft`,
      { title: 'Rain survey', definition },
      1,
    );
    await api(theirs, 'POST', `${instrument}/versions/1/publish`, undefined, draft.row_version);
    await api(theirs, 'POST', `${instrument}/draft`);
    const cite = { id: 'c1', sources: [{ reference_id: source }] };
    const blocks = [
      [{ text: 'Rain fills the invented wells ' }, { text: '(Komba, 2020)', cite }, { text: '.' }],
      [{ text: 'To describe water use in the invented villages.' }],
    ].map((runs) => ({ kind: 'paragraph', runs }));
    await api(theirs, 'PUT', at, { heading: 'Introduction', level: 1, blocks }, row_version);
    await api(theirs, 'POST', `${place}/versions`, { label: 'For the supervisor' });
    await api(theirs, 'POST', `${place}/exports`);
    document_ = documentOf(place);
    const [issue] = await runRecon(theirs, place);
    solution = (await api(theirs, 'POST', `/${project}/issues/${issue.id}/solution`)).id;
    await api(theirs, 'POST', `/${project}/orders`, { items: [{ comment: 'Count the wells.' }] });
    await api(theirs, 'POST', `${place}/inspection`);
    await expect(async () => {
      expect((await api(theirs, 'GET', `${place}/inspection`)).score).not.toBeNull();
      expect((await api(theirs, 'GET', `/${project}/solutions/${solution}`)).status).toBe('ready');
    }).toPass({ timeout: 60_000 });
    await expect(async () => {
      const [made] = (await api(theirs, 'GET', `${place}/exports`)).items;
      expect(made.status).toBe('ready');
    }).toPass({ timeout: 150_000 });
    // Someone who is not the owner finds nothing here, and is not told more.
    await theirs.goto(`/projects/look~${project}`);
    await expect(theirs.getByRole('heading', { name: 'Position not found' })).toBeVisible();
    await expect(theirs.getByText('You are looking')).toHaveCount(0);
  });

  await open('/people', 'Personnel');
  await page.getByLabel('Search').fill(email);
  // Until the search has answered, others with this name are in the list too.
  await expect(page.getByRole('link', { name: 'Neema Mfano' })).toHaveCount(1);
  await page.getByRole('link', { name: 'Neema Mfano' }).click();
  await page.getByRole('button', { name: 'Show projects' }).click();
  const others: string[] = [];
  const real: string[] = [];
  const watch = (r: { method: () => string; url: () => string }) => {
    if (r.method() !== 'GET') others.push(`${r.method()} ${r.url()}`);
    if (r.url().includes('/api/v1/projects') && !r.url().includes('/api/look/')) real.push(r.url());
  };
  owners.on('request', watch);
  const look = async (name: string) => {
    await expect(page.getByText('You are looking. Nothing can be changed.')).toBeVisible();
    await bothSizes(page, `look-${name}`, (f) => info.outputPath(f));
  };
  await page.getByRole('link', { name: /Rain in Kondoa/ }).click();
  await expect(page.getByRole('heading', { name: 'Rain in Kondoa' })).toBeVisible();
  await expect(page.getByRole('link', { name: /I have a document|empty document/ })).toHaveCount(0);
  await look('project');

  const document = page.getByRole('link', { name: /My proposal/ });
  await document.click();
  await expect(page.getByText('Rain fills the invented wells (Komba, 2020).')).toBeVisible();
  await expect(page.getByRole('textbox')).toHaveCount(0);
  await page.getByRole('button', { name: 'Methods' }).click();
  await page.keyboard.press('Control+S');
  await look('document');
  await expect(page.locator('main').getByRole('button')).toHaveText([
    'Introduction',
    'Methods',
    ...(await page.getByRole('button', { name: /^Look: Version/ }).allTextContents()),
  ]);
  await page.getByRole('button', { name: 'Look: Version 1' }).click();
  await expect(page.getByText('You are looking at version 1.')).toBeVisible();
  await expect(page.getByRole('button', { name: 'Bring back this version' })).toHaveCount(0);
  await look('version');
  const check = `${new URL(page.url()).pathname}/check`;

  await page.getByRole('link', { name: /Export my work/ }).click();
  await expect(page.getByRole('button', { name: /Download PDF/ })).toBeVisible();
  await expect(page.locator('main').getByRole('button')).toHaveCount(2);
  await look('files');
  const saving = page.waitForEvent('download');
  await page.getByRole('button', { name: /Download PDF/ }).click();
  expect((await (await saving).createReadStream()).readable).toBe(true);
  await page.getByRole('link', { name: 'See the rules' }).click();
  await expect(page.getByRole('heading', { name: 'Rules of engagement' })).toBeVisible();
  await expect(page.locator('main').getByRole('button')).toHaveCount(0);
  await expect(page.getByRole('combobox')).toHaveCount(0);
  await look('rules');

  // Everything that was checked can be read, and nothing can be decided.
  const root = check.replace(/\/chapters.*/, '');
  const parts = {
    [`audit?document=${document_}`]: 'What is wrong',
    [`solutions/${solution}?document=${document_}`]: 'Why this works',
    'mock-exam': 'Practice score, not a university mark',
    feedback: 'Count the wells.',
    structure: 'Gaps',
    references: 'Dry wells in Dodoma after five years',
    [`references?source=${source}`]: 'Is this source real?',
    [`claims?document=${document_}`]: 'Rain fills the invented wells.',
    forms: 'Rain survey',
    [`forms/${form}`]: 'Did it rain?',
  };
  const change =
    /recon|check|solution|resolve|reopen|approve|adjust|reject|undo|edit|add|remove|prepare|extract|start|mark|save|right/i;
  for (const [path, says] of Object.entries(parts)) {
    await page.goto(`${root}/${path}`);
    const about = page.locator('main').getByText(says).first();
    await expect(about).toBeAttached();
    await expect(page.locator('main').getByRole('button', { name: change })).toHaveCount(0);
    await expect(page.getByRole('textbox')).toHaveCount(0);
    await look(path.replace(/\W.*/, ''));
  }

  // A published form can be tried, because an answer that is tried stays in the page.
  await page.goto(`${root}/forms/${form}/versions/1`);
  await page.locator('.respondent').getByLabel('Yes').check();
  await look('form-version');
  await page.goto(`${root}/forms/${form}/check`);
  await expect(page.getByRole('heading', { name: 'Position not found' })).toBeVisible();

  await page.goto(check);
  await page.getByRole('button', { name: /Introduction/ }).click();
  await expect(page.locator('main').getByRole('button')).toHaveCount(2);
  await expect(page.getByRole('checkbox')).toHaveCount(0);
  await look('check');
  await page.goto(check.replace(/chapters.*/, 'chapters/new'));
  await expect(page.getByRole('heading', { name: 'Position not found' })).toBeVisible();

  owners.off('request', watch);
  expect(others).toEqual([]);
  expect(real).toEqual([]);
  const kept = await page.evaluate(async () => {
    const found: string[] = [];
    for (const { name = '' } of await indexedDB.databases()) {
      const db = await new Promise<IDBDatabase>((done) => {
        const ask = indexedDB.open(name);
        ask.onsuccess = () => done(ask.result);
      });
      for (const store of ['drafts', 'uploads'].filter((s) => db.objectStoreNames.contains(s))) {
        const count = await new Promise<number>((done) => {
          const ask = db.transaction(store).objectStore(store).count();
          ask.onsuccess = () => done(ask.result);
        });
        if (count) found.push(`${store}: ${count}`);
      }
      db.close();
    }
    return found;
  });
  expect(kept).toEqual([]);
  await open('/logbook', 'Logbook');
  await expect(page.getByText('Looked at projects').first()).toBeVisible();
});

test('@alone tips, a message to everyone, and help', async ({ browser: _ }, info) => {
  await open('/tips', 'Tips');
  await page.getByRole('button', { name: 'Add a tip' }).click();
  await page.getByRole('button', { name: 'Save tip' }).click();
  await expect(problem(page).first()).toContainText('Write the tip in English.');
  await expect(page.getByLabel('Place in the list')).toHaveValue('11');
  await page.getByLabel('Tip in English').fill('Drink water while you write.');
  await bothSizes(page, 'tip', (f) => info.outputPath(f));
  await page.getByRole('button', { name: 'Save tip' }).click();
  const tip = page.getByRole('listitem').filter({ hasText: 'Drink water while you write.' });
  await expect(tip).toContainText('Shown');
  await tip.getByRole('button', { name: /^Edit/ }).click();
  await page.getByLabel('Show this tip').uncheck();
  await page.getByRole('button', { name: 'Save tip' }).click();
  await expect(tip).toContainText('Not shown');
  await tip.getByRole('button', { name: /^Remove/ }).click();
  await expect(tip).toHaveCount(0);
  await page.getByRole('button', { name: 'Put it back' }).click();
  await expect(tip).toHaveCount(1);

  const NEWS = 'We rest on Sunday from 02:00 to 03:00.';
  await open('/announcements', 'Broadcast');
  await page.getByLabel('Message').fill(NEWS);
  await page.getByRole('button', { name: /Send to everyone/ }).click();
  await expect(box()).toContainText(NEWS);
  await confirm('Send to everyone');
  await expect(page.getByText('Shown now')).toBeVisible();

  await visitor(async (theirs) => {
    await enlist(theirs, newEmail('help'), 'Rehema Mfano');
    const news = theirs.getByRole('region', { name: 'Announcements' });
    await expect(news).toContainText(NEWS);
    await bothSizes(theirs, 'announced', (f) => info.outputPath(f));
    await news.getByRole('button', { name: 'Hide this message' }).click();
    await theirs.reload();
    await expect(theirs.getByRole('heading', { name: /Rehema/ })).toBeVisible();
    await expect(news).toHaveCount(0);

    await theirs.getByRole('link', { name: 'Get help' }).click();
    await theirs.getByRole('button', { name: 'Send' }).click();
    await expect(problem(theirs)).toContainText('Write your question first.');
    await theirs.getByLabel('What do you need help with?').fill('My margins look odd.');
    await theirs.getByRole('button', { name: 'Send' }).click();
    await expect(theirs.getByText('Not answered yet.')).toBeVisible();

    await open('', 'Sitrep');
    await page.getByRole('link', { name: 'Open: 1 request for help is open' }).click();
    const request = page.getByRole('listitem').filter({ hasText: 'My margins look odd.' });
    await expect(request).toContainText('Rehema Mfano');
    await request.getByRole('button', { name: /^Answer/ }).click();
    await page.getByLabel('Your answer').fill('Choose your university first.');
    await bothSizes(page, 'answer', (f) => info.outputPath(f));
    await page.getByRole('button', { name: 'Send answer' }).click();
    await expect(page.getByText('Answered.')).toBeFocused();
    await expect(request).toHaveCount(0);
    await theirs.reload();
    await expect(theirs.getByText('Choose your university first.')).toBeVisible();
    await bothSizes(theirs, 'help', (f) => info.outputPath(f));
  });
  await open('/announcements', 'Broadcast');
  await page.getByRole('button', { name: /^End:/ }).click();
  await expect(page.getByText('The message is no longer shown.')).toBeFocused();
});

test('@alone Supply shows the spending, and only a fresh code changes a limit', async ({
  browser: _,
}, info) => {
  await visitor(async (theirs) => {
    await enlist(theirs, newEmail('spender'), 'Asha Mfano');
    const project = await newProject(theirs);
    const { place, sections } = await newDocument(theirs, project, 'Introduction');
    await write(theirs, place, sections[0] as string, 'Dirty water is common here.');
    await runRecon(theirs, place);

    await open('/supply', 'Supply');
    await expect(page.getByText(/of \$500\.00$/)).toBeVisible();
    await expect(page.getByRole('region', { name: 'By feature' })).toContainText('Recon');
    await expect(page.getByRole('region', { name: 'By day' }).getByRole('row')).not.toHaveCount(0);
    await bothSizes(page, 'supply', (f) => info.outputPath(f));

    const change = async (usd: string) => {
      await page.getByRole('button', { name: 'Change: For the whole app' }).click();
      await box().getByLabel('US dollars a month').fill(usd);
    };
    await change('a lot');
    await box().getByRole('button', { name: 'Change the limit' }).click();
    await expect(box().getByRole('alert')).toContainText('Enter an amount from 0 to 100,000');
    await bothSizes(page, 'supply-limit', (f) => info.outputPath(f));
    await box().getByLabel('US dollars a month').fill('0.01');
    await confirm('Change the limit');
    await expect(page.getByText('The limit is changed.')).toBeFocused();
    await expect(page.getByText('The limit for the whole app is reached.')).toBeVisible();

    await theirs.goto(`/projects/${project}/audit`);
    // It was everyone's limit, so this person is not told that they used it up.
    await expect(theirs.getByText('not available just now').first()).toBeVisible();
    await open('/supply', 'Supply');
    await change('1,000');
    await confirm('Change the limit');
    await expect(page.getByText(/of \$1,000\.00$/)).toBeVisible();

    // The one switch for all AI is on the Switchboard.
    await page.getByRole('link', { name: 'Go to the switch' }).click();
    await page.getByRole('button', { name: /^Switch off: All AI/ }).click();
    await confirm('Switch off');
    await theirs.reload();
    await expect(theirs.getByText('not available just now').first()).toBeVisible();
    await open('/supply', 'Supply');
    await expect(page.getByText('AI is switched off for everyone.')).toBeVisible();
    await open('/switches', 'Switchboard');
    await page.getByRole('button', { name: /^Switch on: All AI/ }).click();
    await confirm('Switch on');
  });
  await open('', 'Sitrep');
  await expect(page.getByText('AI spending this month')).toBeVisible();
  await open('/logbook', 'Logbook');
  await expect(page.getByText('Changed the AI limit for the whole app').first()).toBeVisible();
});

test('@alone switches work for everyone, and say what they do', async ({ browser: _ }, info) => {
  test.setTimeout(240_000);
  const turn = async (name: string, button: string) => {
    await open('/switches', 'Switchboard');
    await page.getByRole('button', { name, exact: true }).click();
    await confirm(button);
    await expect(page.getByText('Changed.')).toBeFocused();
  };
  await visitor(async (theirs) => {
    await enlist(theirs, newEmail('switches'), 'Zawadi Mfano');
    const project = await newProject(theirs);

    await turn('Switch off: Making Word and PDF files', 'Switch off');
    await turn('Switch off: Bringing in documents', 'Switch off');
    const { editor } = await newDocument(theirs, project, 'Introduction');
    await theirs.goto(editor.replace(/chapters.*/, 'exports'));
    await theirs.getByRole('button', { name: /Export$/ }).click();
    await expect(problem(theirs)).toContainText(
      'Making Word and PDF files is switched off for a short time',
    );
    await expect(problem(theirs)).toContainText('Your work is safe. Try again later.');
    await theirs.goto(`/projects/${project}/chapters/new`);
    await theirs.locator('input[type=file]').setInputFiles('api/practice/1-short-proposal.docx');
    await theirs.getByRole('button', { name: 'Upload this document' }).click();
    await expect(problem(theirs)).toContainText('Bringing in documents is switched off');
    await bothSizes(theirs, 'told-switched-off', (f) => info.outputPath(f));
    await bothSizes(page, 'switched', (f) => info.outputPath(f));
    await turn('Switch on: Making Word and PDF files', 'Switch on');
    await turn('Switch on: Bringing in documents', 'Switch on');

    await open('/switches', 'Switchboard');
    await page.getByRole('button', { name: 'Close BRAINS for a while' }).click();
    await box().getByLabel('What people will read').fill('Back at 15:00.');
    await bothSizes(page, 'maintenance-ask', (f) => info.outputPath(f));
    await confirm('Close BRAINS for a while');
    await theirs.goto('/home');
    await expect(
      theirs.getByRole('heading', { name: 'BRAINS is closed for a short time' }),
    ).toBeVisible();
    await expect(problem(theirs)).toContainText('Back at 15:00.');
    await bothSizes(theirs, 'closed', (f) => info.outputPath(f));
    await visitor(async (stranger) => {
      await stranger.goto('/sign-in');
      await expect(stranger.getByText('Back at 15:00.')).toBeVisible();
    });
    await page.goto('/home');
    await expect(page.getByText('BRAINS is closed to everyone but admins.')).toBeVisible();
    await turn('Open BRAINS again', 'Open BRAINS again');
    await theirs.getByRole('button', { name: /Try again/ }).click();
    await expect(theirs.getByRole('heading', { name: 'Commander Zawadi Mfano' })).toBeVisible();
  });

  const join = async (theirs: Page, email: string) => {
    await theirs.getByLabel('Your name').fill('Invited Mfano');
    await theirs.getByLabel('Call sign').fill(email);
    await theirs.getByLabel('New access code').fill(PASSWORD);
    await theirs.getByRole('button', { name: 'Create account' }).click();
  };
  const guest = newEmail('guest');
  await turn('New accounts: Only by invitation', 'Only by invitation');
  await open('/invitations', 'Invitations');
  await page.getByLabel('Email address').fill(guest);
  await page.getByRole('button', { name: 'Add' }).click();
  await expect(page.getByText(`${guest} may join now.`)).toBeFocused();
  await bothSizes(page, 'invited', (f) => info.outputPath(f));
  await visitor(async (theirs) => {
    await theirs.goto('/sign-up');
    await expect(theirs.getByText('New accounts are by invitation just now.')).toBeVisible();
    await join(theirs, newEmail('not-invited'));
    await expect(problem(theirs)).toContainText('Use the email address that was invited.');
    await bothSizes(theirs, 'by-invitation', (f) => info.outputPath(f));
    await theirs.getByLabel('Call sign').fill(guest);
    await theirs.getByRole('button', { name: 'Create account' }).click();
    await expect(theirs.getByRole('heading', { name: 'Check your comms' })).toBeVisible();
  });
  await page.getByRole('button', { name: `Take back: ${guest}` }).click();
  await expect(page.getByText('Nobody has been invited.')).toBeVisible();

  await turn('New accounts: Close new accounts', 'Close new accounts');
  await visitor(async (theirs) => {
    await theirs.goto('/sign-up');
    await expect(theirs.getByText('We are not taking new accounts just now.')).toBeVisible();
    await join(theirs, newEmail('too-late'));
    await expect(problem(theirs)).toContainText('BRAINS is not taking new accounts just now');
    await expect(problem(theirs)).toContainText('you can still sign in');
  });
  await turn('New accounts: Open to everyone', 'Open to everyone');
});

test('@alone HQ closes after half an hour, on the page that is open', async () => {
  await open('/engine', 'Engine room');
  sql("UPDATE sessions SET two_step_at = two_step_at - interval '31 minutes'");
  // The page asks again by itself within ten seconds, and the door comes back.
  await expect(page.getByRole('button', { name: /Open HQ/ })).toBeVisible({ timeout: 15_000 });
  await expect(page.getByText('Backups are not set up yet')).toHaveCount(0);
  await screenIsSound(page);
  await page.getByLabel('Security code').fill(owner.recovery);
  await page.getByRole('button', { name: /Open HQ/ }).click();
  await expect(page.getByRole('heading', { name: 'Engine room' })).toBeVisible();
});

test('@alone a university is added, and its rules are prepared and published', async ({
  browser: _,
}, info) => {
  await open('/rulebook', 'Rulebook');
  await page.getByRole('button', { name: /Add a university/ }).click();
  await page.getByRole('button', { name: 'Add it' }).click();
  await expect(problem(page)).toContainText('Write the full name.');
  await page.getByLabel('Full name').fill('Mfano University of Tests');
  await page.getByLabel('Short name').fill('MUT');
  await page.getByRole('button', { name: 'Add it' }).click();
  await expect(page.getByText('Mfano University of Tests is added.')).toBeFocused();
  await page.getByRole('link', { name: /Mfano University of Tests/ }).click();
  await expect(page.getByRole('heading', { name: 'Mfano University of Tests' })).toBeVisible();
  await expect(page.getByText('Nothing published yet.')).toBeVisible();

  // Without its proof, a rule can wait in the draft but not be published.
  await page.getByRole('button', { name: /Start a draft/ }).click();
  await page.getByRole('button', { name: 'Add a rule' }).click();
  await page.getByLabel('Rule', { exact: true }).selectOption('Left margin');
  await page.getByLabel('Value').fill('3,5');
  await page.getByRole('button', { name: 'Put it in the draft' }).click();
  await expect(page.getByText('The draft is saved.')).toBeFocused();
  await expect(page.getByText(/Left margin · All work: add the link/)).toBeVisible();
  await expect(page.getByRole('button', { name: /Put these rules in force/ })).toHaveCount(0);
  await bothSizes(page, 'rulebook-draft', (f) => info.outputPath(f));

  await page.getByRole('button', { name: 'Edit: Left margin · All work' }).click();
  await page.getByLabel('Link to the document').fill('https://example.com/rules.pdf');
  await page.getByLabel('Page or section').fill('Page 12');
  await page.getByLabel('The exact words').fill('The left margin shall be 3.5 cm.');
  await bothSizes(page, 'rulebook-rule', (f) => info.outputPath(f));
  await page.getByRole('button', { name: 'Put it in the draft' }).click();
  await expect(page.getByText('Put right before publishing:')).toHaveCount(0);
  await page.getByRole('button', { name: /Put these rules in force/ }).click();
  await confirm('Publish');
  await expect(page.getByText('The new rules are in force.')).toBeFocused();
  await expect(page.getByText('“The left margin shall be 3.5 cm.”')).toBeVisible();
  await bothSizes(page, 'rulebook-published', (f) => info.outputPath(f));

  // A researcher can choose it now, and an admin's step stands in the Logbook.
  await visitor(async (theirs) => {
    await enlist(theirs, newEmail('chooser'), 'Neema Mfano');
    const project = await newProject(theirs);
    await theirs.goto(`/projects/${project}/rules`);
    await theirs
      .getByLabel('Your university')
      .selectOption({ label: 'Mfano University of Tests (MUT)' });
    await expect(theirs.getByText('3.5 cm').first()).toBeVisible();
  });
  await open('/logbook', 'Logbook');
  await expect(page.getByText('Published university rules').first()).toBeVisible();
});
