import { expect, test } from '@playwright/test';
import { api, enlist, newDocument, newEmail, newProject, screenIsSound } from './help';

test('a school is chosen, and the researcher is told what changed', async ({ page }, info) => {
  test.setTimeout(120_000);
  await enlist(page, newEmail('school'));
  const project = await newProject(page);
  await page.goto(`/projects/${project}`);
  await page.getByRole('link', { name: /Rules of engagement/ }).click();
  await expect(page.getByRole('heading', { name: 'Rules of engagement' })).toBeVisible();
  await screenIsSound(page);
  const rule = (name: string) => page.getByRole('listitem').filter({ hasText: name }).first();
  await expect(rule('Line spacing')).toContainText('1.5');
  await expect(rule('Line spacing')).toContainText('Common rule');

  const school = page.getByLabel('Your university');
  await school.selectOption({ label: 'University of Dar es Salaam (UDSM)' });
  const told = page.getByRole('region', { name: 'What changed' });
  const spacing = told.getByRole('row', { name: /Line spacing/ }).getByRole('cell');
  await expect(spacing).toHaveText(['1.5', '2']);
  await expect(told.getByRole('row', { name: /Most similarity/ }).getByRole('cell')).toHaveText([
    '20%',
    '30%',
  ]);
  await expect(told).toContainText('for a dissertation');
  await expect(rule('Line spacing')).toContainText('Rule of UDSM');
  await expect(rule('Left margin')).toContainText('UDSM states this only for a dissertation.');
  await expect(rule('Reference style')).toContainText(
    'We did not find this in the documents we read from UDSM',
  );
  await page.locator('summary[aria-label="Where this comes from: Line spacing"]').click();
  await expect(rule('Line spacing').getByRole('blockquote')).toBeVisible();
  const link = rule('Line spacing').getByRole('link');
  await expect(link).toHaveAttribute('href', /^https?:\/\//);
  await expect(link).toHaveAttribute('rel', /noopener/);
  await screenIsSound(page);
  await page.screenshot({ path: info.outputPath('rules.png'), fullPage: true });

  await page.getByLabel('A dissertation').check();
  await expect(told.getByRole('row', { name: /Top margin/ })).toContainText('4.0 cm');
  await page.reload();
  await expect(page.getByLabel('A dissertation')).toBeChecked();

  // A school that says nothing about pages: that is said, and the switch is told too.
  await school.selectOption({ label: 'Mzumbe University (Mzumbe)' });
  await expect(told).toContainText('We found no page format rules in the documents we read');
  const news = page.getByRole('status').filter({ hasText: 'are in force' });
  await expect(news).toContainText('Top margin');
  await school.selectOption({ label: 'None. Use the common rules' });
  await expect(page.getByText('The common rules are in force.')).toBeVisible();
  await expect(told).toHaveCount(0);

  // A second choice made while the first is still being saved is the one that counts.
  await page.route('**/rules/school*', async (route) => {
    await twice;
    await route.continue();
  });
  let go = () => {};
  const twice = new Promise<void>((done) => {
    go = done;
  });
  await school.selectOption({ label: 'University of Dodoma (UDOM)' });
  await school.selectOption({ label: 'Mzumbe University (Mzumbe)' });
  go();
  await expect(page.getByText('The rules of Mzumbe University are in force.')).toBeVisible();
  await expect(school.locator('option:checked')).toHaveText('Mzumbe University (Mzumbe)');
});

test('the level of study can be chosen later, and changes the rules', async ({ page }) => {
  await enlist(page, newEmail('level'));
  await page.goto(`/projects/${await newProject(page)}/rules?kind=dissertation`);
  await page
    .getByLabel('Your university')
    .selectOption({ label: 'Tumaini University Makumira (TUMA)' });
  const chapters = page
    .getByRole('listitem')
    .filter({ hasText: /^Chapters:/ })
    .first();
  await expect(chapters).toContainText('Five chapters');
  await page.getByLabel('Your level of study').selectOption({ label: "Master's" });
  await expect(page.getByRole('status').filter({ hasText: 'level of study' })).toContainText(
    'Six chapters',
  );
  await expect(chapters).toContainText('Six chapters');
  await page.reload();
  await expect(page.getByLabel('Your level of study').locator('option:checked')).toHaveText(
    "Master's",
  );
  await screenIsSound(page);
});

test('an own rule is set, refused, explained and removed', async ({ page }, info) => {
  await enlist(page, newEmail('own'));
  const project = await newProject(page);
  await page.goto(`/projects/${project}/rules`);
  const rule = page.getByRole('listitem').filter({ hasText: 'Left margin' }).first();
  await page.getByRole('button', { name: 'Set my own: Left margin' }).press('Enter');
  const value = page.getByLabel('Value');
  await expect(value).toBeFocused();
  await value.fill('wide');
  await value.press('Enter');
  await expect(rule).toContainText('Enter a number, such as 2.5.');
  await value.fill('60');
  await value.press('Enter');
  await expect(rule).toContainText('less than or equal to 6');
  await screenIsSound(page);
  await value.fill('3,5');
  await page.getByLabel('Why?').fill('My supervisor asked for it.');
  await page.getByRole('button', { name: 'Save my rule' }).press('Enter');
  await expect(rule).toContainText('3.5 cm');
  await expect(rule).toContainText('Your own rule');
  await expect(rule).toContainText('Why: My supervisor asked for it.');
  await expect(rule).toContainText('It takes the place of 4.0 cm (common rule).');
  await expect(rule.getByRole('heading')).toBeFocused();

  // For both kinds of document, which the other kind then shows.
  await page.getByRole('button', { name: 'Set my own: Viva' }).click();
  await page.getByLabel('Value').selectOption('Not required');
  await page.getByLabel('Use it for').selectOption('Proposals and dissertations');
  await page.getByRole('button', { name: 'Save my rule' }).click();
  await expect(page.getByText('Viva is now Not required, as you chose.')).toBeVisible();
  await page.getByLabel('A dissertation').check();
  const remove = page.getByRole('button', { name: 'Remove my rule: Viva' });
  await expect(remove).toBeVisible();
  await expect(rule).toContainText('4.0 cm');
  await remove.click();
  await expect(page.getByText('Your own rule for \u201cViva\u201d is gone.')).toBeVisible();

  await page.getByRole('button', { name: 'Set my own: Mark sheet' }).click();
  await page.getByLabel('Marks 1', { exact: true }).fill('99');
  await page.getByRole('button', { name: 'Save my rule' }).click();
  await expect(page.getByText('The marks must add up to 100')).toBeVisible();
  await screenIsSound(page);
  await page.screenshot({ path: info.outputPath('own-rule.png'), fullPage: true });
});

test('newer rules wait until the researcher accepts them', async ({ page }) => {
  await enlist(page, newEmail('newer'));
  const project = await newProject(page);
  // A new version of a school's rules cannot be made here, so the answer is changed on its way.
  let newer = true;
  await page.route('**/rules?kind=*', async (route) => {
    const got = await route.fetch();
    await route.fulfill({ response: got, json: { ...(await got.json()), newer_rules: newer } });
  });
  await page.goto(`/projects/${project}/rules`);
  await expect(page.getByRole('heading', { name: 'There are newer rules' })).toBeVisible();
  await screenIsSound(page);
  newer = false;
  await page.getByRole('button', { name: 'Use the newer rules' }).click();
  await expect(page.getByText('The newer rules are in force.')).toBeVisible();
  await expect(page.getByText('None of the rules on this page has a new value.')).toBeVisible();
  await expect(page.getByRole('heading', { name: 'There are newer rules' })).toHaveCount(0);
  await page.unrouteAll({ behavior: 'wait' });
});

test('another researcher cannot open the rules or the exports', async ({ page, browser }) => {
  test.setTimeout(120_000);
  await enlist(page, newEmail('mine'));
  const project = await newProject(page);
  const { place } = await newDocument(page, project, 'One');
  const made = await api(page, 'POST', `${place}/exports`);
  const context = await browser.newContext();
  const stranger = await context.newPage();
  await enlist(stranger, newEmail('stranger'), 'Baraka Mfano');
  for (const path of ['rules', 'exports', `exports?document=${place.split('/').at(-1)}`]) {
    await stranger.goto(`/projects/${project}/${path}`);
    await expect(stranger.getByRole('heading', { name: 'Position not found' })).toBeVisible();
    await expect(stranger.getByText('My proposal')).toHaveCount(0);
  }
  await screenIsSound(stranger);
  for (const path of [
    `/${project}/rules`,
    `${place}/exports`,
    `/${project}/exports/${made.id}`,
    `/${project}/exports/${made.id}/pdf`,
  ]) {
    const got = await stranger.request.get(`/api/v1/projects${path}`);
    expect(got.status(), path).toBe(404);
  }
  await context.close();
});
