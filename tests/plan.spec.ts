import { expect, type Page, test } from '@playwright/test';
import {
  addSource,
  api,
  documentOf,
  enlist,
  newDocument,
  newEmail,
  newProject,
  problem,
  screenIsSound,
  write,
} from './help';

test.describe.configure({ timeout: 180_000 });

const AIM = 'To compare dry wells in villages with and without a keeper.';
/** A study with one specific objective and two variables. */
async function study(page: Page, name: string) {
  await enlist(page, newEmail(name));
  const project = await newProject(page);
  const add = async (kind: string, content: string, details: object) =>
    (await api(page, 'POST', `/${project}/research`, { kind, content, details })).id as string;
  const aim = await add('objective', AIM, { scope: 'specific' });
  const variable = (called: string) =>
    add('variable', called, { name: called, role: 'descriptive', measurement: 'nominal' });
  await variable('Well is dry');
  await variable('Village has a keeper');
  return { project, aim };
}

test('an analysis plan is made, locked, and changed only with a reason', async ({ page }, info) => {
  const { project } = await study(page, 'plan');
  const shot = (name: string) =>
    page.screenshot({ path: info.outputPath(`${name}.png`), fullPage: true });
  await page.goto(`/projects/${project}/analysis-plan`);
  await expect(page.getByText('No op order yet.')).toBeVisible();
  await screenIsSound(page);
  await page.getByRole('button', { name: /Make an analysis plan/ }).click();
  await expect(page.getByText(/No analysis answers this objective/)).toBeVisible();
  await expect(page.getByRole('button', { name: /Lock analysis plan/ })).toHaveCount(0);

  await page.getByRole('button', { name: /Plan an analysis/ }).click();
  const form = page.getByRole('form', { name: /Plan an analysis/ });
  await form.getByRole('button', { name: /Save/ }).click();
  await expect(problem(page)).toContainText('Choose the objective.');
  await form.getByLabel('Objective', { exact: true }).selectOption({ index: 1 });
  await form.getByLabel('Variable 1', { exact: true }).selectOption('Variable: Well is dry');
  await form.getByLabel('Its part 1').selectOption('outcome');
  await form.getByRole('button', { name: 'Add a variable' }).click();
  await form
    .getByLabel('Variable 2', { exact: true })
    .selectOption('Variable: Village has a keeper');
  await form.getByLabel('Its part 2').selectOption('exposure');
  await expect(form.getByRole('status')).toContainText('Chi-square test');
  await form.getByRole('button', { name: 'Use this method' }).click();
  await expect(form.getByLabel('Backup test')).toHaveValue('fisher_exact');
  await form.getByLabel(/^Why this method/).fill('Both are groupings, and each well counts once.');
  await screenIsSound(page);
  await shot('step');
  await form.getByRole('button', { name: /Save/ }).click();
  await expect(page.getByText('The analysis is saved.')).toBeFocused();

  const basics = page.getByRole('form', { name: /What holds for the whole plan/ });
  await basics.getByLabel('Main outcome').selectOption('Variable: Well is dry');
  await basics.getByLabel('What you will do about missing answers').fill('They are left out.');
  await basics.getByRole('button', { name: /Save/ }).click();
  await expect(page.getByText('The plan is saved.')).toBeFocused();

  await page.getByRole('button', { name: /Lock analysis plan/ }).click();
  const lock = page.getByRole('form', { name: 'Lock this plan?' });
  await lock.getByRole('button', { name: /Lock analysis plan/ }).click();
  await expect(problem(page)).toContainText('Say whether you have seen the data.');
  await lock.getByLabel('Each method answers its objective.').check();
  await lock.getByLabel(/^The main outcome and the plan/).check();
  await lock.getByLabel('No, not yet').check();
  await screenIsSound(page);
  await shot('lock');
  await lock.getByRole('button', { name: /Lock analysis plan/ }).click();
  await expect(page.getByText('Your analysis plan can no longer change.')).toBeFocused();
  await expect(page.getByRole('button', { name: /^(Edit|Remove)/ })).toHaveCount(0);
  await screenIsSound(page);
  await shot('locked');

  // A later change is a new version, with the reason beside it for good.
  await page.getByRole('button', { name: /Change the plan, with a reason/ }).click();
  await expect(page.getByRole('heading', { name: /^Version 2/ })).toBeVisible();
  await page.getByLabel('Significance level').fill('5');
  await page
    .getByRole('form', { name: /whole plan/ })
    .getByRole('button', { name: /Save/ })
    .click();
  await expect(problem(page)).toContainText('from 0.001 to 0.2');
  await page.getByLabel('Significance level').fill('0,01');
  await page
    .getByRole('form', { name: /whole plan/ })
    .getByRole('button', { name: /Save/ })
    .click();
  await expect(page.getByText('The plan is saved.')).toBeFocused();
  await page.getByRole('button', { name: /Lock analysis plan/ }).click();
  await lock.getByLabel('Each method answers its objective.').check();
  await lock.getByLabel(/^The main outcome and the plan/).check();
  await lock.getByLabel('Yes', { exact: true }).check();
  await lock.getByRole('button', { name: /Lock analysis plan/ }).click();
  await expect(problem(page)).toContainText('Give the reason');
  await lock
    .getByLabel('Why does the plan change?')
    .fill('My supervisor asked for a stricter level.');
  await lock.getByRole('button', { name: /Lock analysis plan/ }).click();
  await expect(page.getByText('Version 1 to version 2')).toBeVisible();
  await expect(page.getByText('My supervisor asked for a stricter level.')).toBeVisible();
  await expect(page.getByText('The data had already been seen.')).toBeVisible();
  await screenIsSound(page);
  await shot('changed');
  await page.getByRole('button', { name: /^Version 1/ }).click();
  await expect(page.getByRole('heading', { level: 2, name: /^Version 1/ })).toContainText(
    'Replaced',
  );
});

test('a sample size shows its working and is kept with its reasons', async ({ page }, info) => {
  await enlist(page, newEmail('size'));
  const project = await newProject(page);
  await page.goto(`/projects/${project}/sample-size`);
  await page.getByRole('button', { name: /Calculate/ }).click();
  await expect(problem(page)).toContainText('Write a number.');
  await page.getByLabel(/^How common it probably is/).fill('50');
  await page.getByRole('button', { name: /Calculate/ }).click();
  // Worked out by hand: 1.96^2 x 0.5 x 0.5 / 0.05^2 = 384.1, and people are whole.
  await expect(page.getByRole('heading', { name: '385 people' })).toBeFocused();
  await screenIsSound(page);
  await page.getByText('Clusters, a small population and people who may not answer').click();
  await page.getByLabel(/^People who may not answer/).fill('10');
  await expect(page.getByText('Calculate again before you save.')).toBeVisible();
  await page.getByRole('button', { name: /Calculate/ }).click();
  await expect(page.getByRole('heading', { name: '427 people' })).toBeFocused();
  await page.getByRole('button', { name: /Save this sample size/ }).click();
  await expect(problem(page)).toContainText('Say where the expected value comes from.');
  await page
    .getByLabel('Where the expected value comes from')
    .fill('No study says, so 50 percent.');
  await page.getByLabel(/^Why this margin of error/).fill('Usual for a district survey.');
  await screenIsSound(page);
  await page.screenshot({ path: info.outputPath('size.png'), fullPage: true });
  await page.getByRole('button', { name: /Save this sample size/ }).click();
  await expect(page.getByText('The sample size is saved with its reasons.')).toBeFocused();
  await page.reload();
  await expect(page.getByRole('heading', { name: /427 people/ })).toBeVisible();
  await page.getByText('The working, step by step').click();
  await expect(page.getByText('Usual for a district survey.')).toBeVisible();
  await screenIsSound(page);
});

test('a section is drafted from a real source, and only approval puts it in', async ({
  page,
}, info) => {
  const { project, aim } = await study(page, 'draft');
  const { place, sections, editor } = await newDocument(page, project, 'Literature');
  const section = sections[0] as string;
  await write(page, place, section, 'My own first line.');
  const source = await addSource(page, project);
  const { details, region } = source;
  const link = { details, region, objective_ids: [aim] };
  await api(page, 'PUT', `/${project}/references/${source.id}`, link, source.row_version);

  await page.goto(editor);
  await page.getByRole('button', { name: /Let BRAINS draft this section/ }).click();
  await expect(page.getByRole('heading', { name: 'Draft: Literature' })).toBeFocused();
  await page.getByText('Not yet possible').click();
  await expect(page.getByText(/Data processing.*needs a locked analysis plan/)).toBeVisible();
  await page.getByRole('button', { name: /Write it/ }).click();
  await expect(problem(page)).toContainText('Choose what to write.');
  await page.getByLabel('What should it write?').selectOption('Literature on one objective');
  await page.getByLabel('On which objective?').selectOption({ index: 1 });
  await page.getByLabel('Keep what is there').check();
  await screenIsSound(page);
  await page.screenshot({ path: info.outputPath('draft.png'), fullPage: true });
  await page.getByRole('button', { name: /Write it/ }).click();

  await expect(page.getByRole('button', { name: /^Green light/ })).toBeVisible({ timeout: 40_000 });
  await expect(page.getByText(/it points the same way \(Komba, 2020\)/)).toBeVisible();
  const before = await api(page, 'GET', `${place}/sections/${section}`);
  expect(before.blocks, 'nothing changes before approval').toHaveLength(1);
  await screenIsSound(page);
  await page.getByRole('button', { name: /^Green light/ }).click();
  await expect(page.getByText('Green light confirmed.')).toBeVisible();
  await page.getByRole('link', { name: 'Back to the chapter' }).click();
  await expect(page).toHaveURL(new RegExp(`${documentOf(place)}#${section}$`));
  const after = await api(page, 'GET', `${place}/sections/${section}`);
  expect(after.blocks[0].runs[0].text).toBe('My own first line.');
  expect(JSON.stringify(after.blocks[1])).toContain(source.id);
});
