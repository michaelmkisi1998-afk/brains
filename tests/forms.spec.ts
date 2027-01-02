import { expect, type Page, test } from '@playwright/test';
import { api, enlist, newEmail, newProject, problem, screenIsSound } from './help';

test.describe.configure({ timeout: 240_000 });

const FAR = 'To measure how far people walk for water.';
const CONSENT = 'I am from an invented study. You may say no at any time.';
const ask = (key: string, type: string, label: string, more: object = {}) => ({
  ...{ key, type, label: { en: label } },
  ...more,
});
/** The form that the first test builds by hand on a large screen. */
const FORM = {
  languages: ['en'],
  requires_consent: true,
  consent_text: { en: CONSENT },
  sections: [
    {
      title: { en: 'The household' },
      questions: [
        ask('fetches', 'yes_no', 'Do you fetch water?', { required: true }),
        ask('minutes', 'integer', 'How many minutes do you walk?', {
          constraints: { min: 0, max: 600 },
          relevance: { question: 'fetches', is: 'equals', value: true },
        }),
        ask('children', 'repeat_group', 'Children', {
          questions: [ask('litres', 'integer', 'Litres carried')],
        }),
        ask('total_litres', 'calculated', 'All litres', {
          calculation: { sum_of: ['children', 'litres'] },
        }),
      ],
    },
  ],
};

const form = (page: Page, project: string, title = 'Water survey') =>
  api(page, 'POST', `/${project}/instruments`, { kind: 'questionnaire', title });
const secured = (page: Page) =>
  expect(page.locator('[data-state=saved]')).toBeVisible({ timeout: 20_000 });
/** Below the large screens one area shows at a time. */
async function show(page: Page, area: 'Questions' | 'Change' | 'Try it') {
  const tab = page.getByRole('radio', { name: area, exact: true });
  if (await tab.isVisible()) await tab.check();
}

async function build(page: Page, shot: (name: string) => Promise<unknown>) {
  const list = page.getByRole('navigation', { name: 'Questions in order' });
  const add = async (type: string, label: string) => {
    await page.getByLabel('Type of the new question').selectOption(type);
    await page.getByRole('button', { name: /New question/ }).click();
    const name = type === 'Worked out' ? 'Name of the result' : 'Question';
    await page
      .getByLabel(type === 'Repeat group' ? 'Name of the group' : name, { exact: true })
      .fill(label);
    await expect(list.getByRole('button', { name: label })).toBeVisible();
  };
  await page.getByLabel('Ask for consent first').check();
  await page.getByLabel('Consent text').fill(CONSENT);
  await page.getByRole('button', { name: 'Add a section' }).click();
  await page.getByLabel('Title of the section').fill('The household');
  await add('Yes or no', 'Do you fetch water?');
  await page.getByLabel('An answer is required').check();

  await add('Whole number', 'How many minutes do you walk?');
  await page.getByLabel('Lowest').fill('0');
  await page.getByLabel('Highest').fill('six');
  await expect(page.getByText('Write a whole number, such as 12.')).toBeVisible();
  await page.getByLabel('Highest').fill('600');
  await page.getByRole('button', { name: 'Ask this only sometimes' }).click();
  await page.getByLabel('Condition 1: question').selectOption('Do you fetch water?');
  await page.getByLabel('Condition 1: answer').selectOption('Yes');
  await expect(list.getByRole('button', { name: /minutes/ })).toContainText('Asked only sometimes');

  await screenIsSound(page);
  await shot('rule');

  await add('Repeat group', 'Children');
  await add('Whole number', 'Litres carried');
  await expect(list.getByRole('button', { name: /3\.1\. Litres carried/ })).toBeVisible();
  await list.getByRole('button', { name: /The household/ }).click();
  await add('Worked out', 'All litres');
  await page.getByLabel('What do you want to know?').selectOption('A total over a repeat group');
  await page.getByRole('combobox', { name: 'Repeat group', exact: true }).selectOption('Children');
  await page.getByLabel('Question inside it').selectOption('Litres carried');
  await expect(
    page.getByText('the total of “Litres carried” over all of “Children”'),
  ).toBeVisible();

  await screenIsSound(page);
  await shot('sum');

  // A new short name reaches the rule and the calculation that use it.
  await list.getByRole('button', { name: /Do you fetch water/ }).click();
  await page.getByText('More: short name and place').click();
  await expect(page.getByLabel('Short name')).toHaveValue('fetch_water');
  await page.getByLabel('Short name').fill('fetches');
  await list.getByRole('button', { name: /How many minutes/ }).click();
  await expect(page.getByLabel('Condition 1: question')).toHaveValue('fetches');

  // By keyboard, and back.
  const row = list.getByRole('button', { name: /How many minutes/ });
  await row.focus();
  await page.keyboard.press('Alt+ArrowDown');
  await expect(row).toContainText('3. How many');
  await expect(row).toBeFocused();
  await page.keyboard.press('Alt+ArrowUp');
  await expect(row).toContainText('2. How many');

  // Another type puts the choices aside, and a removed question returns with everything.
  await add('Choose one', 'Main source of water');
  await page.getByLabel('Choice 1', { exact: true }).fill('River');
  await page.keyboard.press('Enter');
  await expect(page.getByLabel('Choice 2', { exact: true })).toBeFocused();
  await page.keyboard.type('Well');
  await screenIsSound(page);
  await page.getByLabel('Type of answer').selectOption('Date');
  await expect(
    page.getByText('The choices do not fit this type, so they are put aside.'),
  ).toBeVisible();
  await page.getByLabel('Type of answer').selectOption('Choose several');
  await expect(page.getByLabel('Choice 2', { exact: true })).toHaveValue('Well');
  await page.getByRole('button', { name: 'Remove', exact: true }).click();
  await expect(page.getByText('“Main source of water” is removed.')).toBeFocused();
  await page
    .getByRole('button', { name: /Fall back/ })
    .first()
    .click();
  await expect(list.getByRole('button', { name: /Main source of water/ })).toBeVisible();
  await list.getByRole('button', { name: /Main source of water/ }).click();
  await page.getByRole('button', { name: 'Remove', exact: true }).click();
}

test('a questionnaire is built, tried, put right, published, and begun again', async ({
  page,
  isMobile,
}, info) => {
  await enlist(page, newEmail('forms'));
  const project = await newProject(page);
  const objective = { kind: 'objective', content: FAR, details: { scope: 'specific' } };
  await api(page, 'POST', `/${project}/research`, objective);
  const shot = (name: string) =>
    page.screenshot({ path: info.outputPath(`${name}.png`), fullPage: true });

  await page.goto(`/projects/${project}`);
  await page
    .getByRole('link', { name: /Loadout/ })
    .filter({ visible: true })
    .click();
  await expect(page.getByText('No loadout yet.')).toBeVisible();
  await screenIsSound(page);
  await page.getByRole('button', { name: /Make a form/ }).click();
  await page.getByRole('button', { name: /Make this form/ }).click();
  await expect(problem(page)).toContainText('Give the form a name.');
  await page.getByLabel('Name of the form').fill('Water survey');
  await page.getByLabel(/^Empty/).check();
  await screenIsSound(page);
  await shot('make');
  await page.getByRole('button', { name: /Make this form/ }).click();
  await expect(page.getByRole('heading', { name: 'Water survey', level: 1 })).toBeVisible();
  const id = page.url().split('/').at(-1) as string;
  const place = `/${project}/instruments/${id}`;
  if (isMobile) {
    await expect(page.getByText('On a phone you can try the form')).toBeVisible();
    await expect(page.getByRole('button', { name: 'Add a section' })).toHaveCount(0);
    await api(page, 'PUT', `${place}/draft`, { title: 'Water survey', definition: FORM }, 1);
    await page.reload();
  } else {
    await build(page, shot);
  }
  await secured(page);
  const { draft } = await api(page, 'GET', place);
  const { sections, ...head } = draft.definition;
  expect(head).toEqual({
    languages: ['en'],
    requires_consent: true,
    consent_text: { en: CONSENT },
  });
  const [built] = sections;
  expect(built.questions.map((q: { key: string }) => q.key)).toEqual(
    isMobile
      ? ['fetches', 'minutes', 'children', 'total_litres']
      : ['fetches', 'minutes_walk', 'children', 'all_litres'],
  );

  // What a respondent sees: consent first, one question at a time, and nothing is sent.
  const sent: string[] = [];
  page.on('request', (r) => r.method() !== 'GET' && sent.push(r.url()));
  await show(page, 'Try it');
  const phone = page.locator('.respondent');
  await page.getByRole('button', { name: 'Start again' }).click();
  await expect(phone).toContainText(CONSENT);
  const [yes, no] = [
    phone.getByRole('button', { name: 'Agree', exact: true }),
    phone.getByRole('button', { name: 'Does not agree' }),
  ];
  const looks = (one: typeof yes) =>
    one.evaluate((e) => {
      const { color, backgroundColor, fontSize, fontWeight, borderColor, width } =
        getComputedStyle(e);
      return [color, backgroundColor, fontSize, fontWeight, borderColor, width];
    });
  expect(await looks(yes)).toEqual(await looks(no));
  expect(await phone.evaluate((e) => getComputedStyle(e).fontFamily)).not.toContain('Saira');
  await expect(phone).toHaveAttribute('data-sound', 'none');
  // Light, and still: nothing in it moves or is set to move.
  expect(await phone.evaluate((e) => getComputedStyle(e).backgroundColor)).toBe(
    'rgb(255, 255, 255)',
  );
  const moving = await phone.evaluate(
    (e) =>
      [e, ...e.querySelectorAll('*')].filter((one) => {
        const { animationName, transitionDuration } = getComputedStyle(one);
        return animationName !== 'none' || Number.parseFloat(transitionDuration) > 0;
      }).length,
  );
  expect(moving).toBe(0);
  expect(await phone.evaluate((e) => e.getAnimations({ subtree: true }).length)).toBe(0);
  await screenIsSound(page);
  await shot('consent');
  await no.click();
  await expect(phone).toContainText('Thank you for your time.');
  await expect(phone.getByRole('button')).toHaveCount(0);
  await page.getByRole('button', { name: 'Start again' }).click();
  await yes.click();
  await expect(phone).toContainText('Question 1 of 2');
  await phone.getByRole('button', { name: 'Next' }).click();
  await expect(phone.getByRole('alert')).toHaveText('Please answer this question.');
  await phone.getByLabel('Yes').check();
  await expect(phone).toContainText('Question 1 of 3');
  await phone.getByRole('button', { name: 'Next' }).click();
  await phone.getByLabel(/How many minutes/).fill('700');
  await phone.getByLabel(/How many minutes/).press('Enter');
  await expect(phone.getByRole('alert')).toHaveText('This is too high.');
  await screenIsSound(page);
  await shot('question');
  await phone.getByLabel(/How many minutes/).fill('45');
  await phone.getByRole('button', { name: 'Next' }).click();
  await phone.getByRole('button', { name: 'Add one' }).click();
  await phone.getByRole('button', { name: 'Add one' }).click();
  await phone.getByRole('button', { name: 'Next' }).click();
  await expect(phone).toContainText('Children: 1');
  await phone.getByLabel(/Litres carried/).fill('20');
  await phone.getByRole('button', { name: 'Next' }).click();
  await expect(phone).toContainText('Children: 2');
  await phone.getByLabel(/Litres carried/).fill('5');
  await phone.getByRole('button', { name: 'Next' }).click();
  await expect(phone).toContainText('That was the last question.');
  await expect(page.getByText('All litres: 25')).toBeVisible();
  expect(sent, 'nothing that is tried is sent').toEqual([]);

  // Something is wrong, the check says so, and leads to the question.
  await show(page, 'Questions');
  await page.getByRole('button', { name: /Do you fetch water/ }).click();
  await screenIsSound(page);
  await shot('builder');
  await page.getByLabel('Question', { exact: true }).fill('');
  await page.getByRole('button', { name: /Deploy form/ }).click();
  await expect(page.getByRole('heading', { name: 'Final check' })).toBeVisible();
  await expect(page.getByText(/has no words in English/)).toBeVisible();
  await expect(page.getByRole('button', { name: /Deploy form/ })).toHaveCount(0);
  await expect(page.getByText(FAR).first()).toBeVisible();
  await screenIsSound(page);
  await shot('problems');
  await page.getByRole('link', { name: /Open it: Question "fetches" has no words/ }).click();
  await page.getByLabel('Question', { exact: true }).fill('Do you fetch water?');
  if (!isMobile) {
    await page.getByText('Choose from your study').click();
    await page.getByLabel(/^Objective|^Specific objective/).check();
  }
  await secured(page);
  await page.getByRole('button', { name: /Deploy form/ }).click();
  await expect(page.getByText('All clear. Nothing stops this form.')).toBeVisible();
  await expect(page.getByText(CONSENT)).toBeVisible();
  await expect(
    page.getByText(
      'Once published, this version cannot change. You can publish a new version later.',
    ),
  ).toBeVisible();
  await screenIsSound(page);
  await shot('final-check');
  await page.getByRole('button', { name: /Deploy form/ }).click();
  await expect(
    page.getByRole('heading', { name: 'Form deployed. Version 1 is published.' }),
  ).toBeFocused();
  await screenIsSound(page);
  await page.getByRole('link', { name: 'Look at version 1' }).click();
  await expect(page.getByText(/It never changes\./).first()).toBeVisible();
  await expect(page.getByText('“Do you fetch water?” is yes')).toBeVisible();
  await expect(page.getByRole('main').getByRole('textbox')).toHaveCount(0);
  await screenIsSound(page);
  await shot('published');

  await page.getByRole('link', { name: 'Back to the form' }).click();
  await page.getByRole('button', { name: /New version/ }).click();
  await expect(page.getByText('Version 2 is ready to change.')).toBeVisible();
  await expect(page.getByText(/Version 2, a draft/)).toBeVisible();
  await page.getByRole('link', { name: 'All forms' }).click();
  await expect(page.getByText('Version 2 is a draft · Version 1 is published')).toBeVisible();
  await screenIsSound(page);
  await shot('list');
  await page.getByRole('button', { name: 'Put away: Water survey' }).click();
  await expect(page.getByText('“Water survey” is put away. Nothing is deleted.')).toBeFocused();
  await page.getByRole('link', { name: 'Water survey' }).click();
  await expect(page.getByText('This form is put away.')).toBeVisible();
  await screenIsSound(page);
  await page.getByRole('button', { name: 'Bring back' }).click();
  await expect(page.getByRole('button', { name: /Deploy form/ })).toBeVisible();
});

test('a change made somewhere else is shown, and nothing typed is lost', async ({
  page,
  context,
  isMobile,
}, info) => {
  await enlist(page, newEmail('clash'));
  const project = await newProject(page);
  const { id } = await form(page, project);
  const place = `/${project}/instruments/${id}`;
  const save = (title: string, definition: object, version: number) =>
    api(page, 'PUT', `${place}/draft`, { title, definition }, version);
  const { draft } = await save('Water survey', FORM, 1);
  await page.goto(`/projects/${project}/forms/${id}?question=minutes`);
  const label = page.getByLabel('Question', { exact: true });
  await expect(label).toHaveValue('How many minutes do you walk?');

  const [section] = FORM.sections;
  const theirs = { ...FORM, sections: [{ ...section, questions: section?.questions.slice(0, 2) }] };
  await save('Water survey', theirs, draft.row_version);
  await label.fill('How long do you walk, in minutes?');
  await expect(
    page.getByRole('heading', { name: 'This form was changed somewhere else' }),
  ).toBeFocused({ timeout: 20_000 });
  await expect(page.getByRole('region', { name: 'Your form' })).toContainText('All litres');
  await screenIsSound(page);
  await page.screenshot({ path: info.outputPath('clash.png'), fullPage: true });
  await page.getByRole('button', { name: 'Go on with my form' }).click();
  await secured(page);
  await expect(label).toHaveValue('How long do you walk, in minutes?');
  const kept = async () => (await api(page, 'GET', place)).draft.definition.sections[0].questions;
  expect((await kept()).map((q: { label: { en: string } }) => q.label.en)).toEqual([
    ...['Do you fetch water?', 'How long do you walk, in minutes?', 'Children', 'All litres'],
  ]);

  // Without a connection the text waits on this device, and the next page brings it back.
  await context.route('**/instruments/**', (route) => route.abort());
  await label.fill('Minutes on foot');
  await expect(page.locator('[data-state=offline]')).toBeVisible({ timeout: 20_000 });
  await screenIsSound(page);
  page.on('dialog', (dialog) => dialog.accept());
  await page.goto('/home');
  await context.unroute('**/instruments/**');
  await page.goto(`/projects/${project}/forms/${id}?question=minutes`);
  await expect(page.getByText(/^We found changes from/)).toBeVisible();
  await expect(label).toHaveValue('Minutes on foot');
  await secured(page);
  expect((await kept())[1].label.en).toBe('Minutes on foot');

  // The same, when that version was published in the meantime: it goes into the next draft.
  await context.route('**/instruments/**', (route) => route.abort());
  await label.fill('Walking time');
  await expect(page.locator('[data-state=offline]')).toBeVisible({ timeout: 20_000 });
  await page.goto('/home');
  await context.unroute('**/instruments/**');
  const now = (await api(page, 'GET', place)).draft.row_version;
  await api(page, 'POST', `${place}/versions/1/publish`, undefined, now);
  await page.goto(`/projects/${project}/forms/${id}`);
  await expect(page.getByText(/still on this device. Start a new version/)).toBeVisible();
  await page.getByRole('button', { name: /New version/ }).click();
  await expect(page.getByText(/^We found changes from/)).toBeVisible();
  await secured(page);
  expect((await kept())[1].label.en).toBe('Walking time');

  // The respondent's own words follow the language of the form.
  if (isMobile) return;
  await page.getByRole('button', { name: /Standing orders/ }).click();
  await page.getByRole('checkbox', { name: 'Swahili' }).check();
  await page.getByLabel('Consent text (Swahili)').fill('Unaweza kukataa wakati wowote.');
  await page.getByRole('radio', { name: 'Swahili' }).check();
  const phone = page.locator('.respondent');
  await expect(phone).toHaveAttribute('lang', 'sw');
  await expect(phone).toContainText('Unaweza kukataa wakati wowote.');
  await screenIsSound(page);
  await page.screenshot({ path: info.outputPath('swahili.png'), fullPage: true });
  await phone.getByRole('button', { name: 'Nakubali' }).click();
  await expect(phone).toContainText('Swali la 1 kati ya 2');
});
