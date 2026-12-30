import { expect, test } from '@playwright/test';
import {
  api,
  enlist,
  newDocument,
  newEmail,
  newProject,
  problem,
  runRecon,
  screenIsSound,
  write,
} from './help';

test.describe.configure({ timeout: 180_000 });

test('the parts of a study are found, corrected, linked and looked at again', async ({
  page,
  isMobile,
}, info) => {
  await enlist(page, newEmail('structure'));
  const project = await newProject(page);
  const shot = (name: string) =>
    page.screenshot({ path: info.outputPath(`${name}.png`), fullPage: true });
  await page.goto(`/projects/${project}/structure`);
  await expect(page.getByText('The parts of your research will be here.')).toBeVisible();
  await screenIsSound(page);

  const { place, sections } = await newDocument(page, project, 'Problem', 'Objectives');
  await write(page, place, sections[0] as string, 'Dirty water is common.');
  await write(
    page,
    place,
    sections[1] as string,
    'To describe water use in the invented villages.',
    'To measure how far people walk for water.',
    'How far do people walk for water?',
    'To count the wells that work.',
  );
  await runRecon(page, place);

  await page.goto(`/projects/${project}`);
  await expect(page.getByRole('region', { name: /Next move/ })).toContainText(
    'A critical weak point is open',
  );
  const map = page.getByRole('region', { name: /Operation map/ });
  await expect(map.getByRole('radio', { name: isMobile ? 'List' : 'Map' })).toBeChecked();
  // The same facts in both, and a screen reader gets the list either way.
  const facts = await map.getByRole('listitem').allInnerTexts();
  expect(facts).toHaveLength(4);
  await expect(map).toContainText('This objective has no research question or hypothesis.');
  await screenIsSound(page);
  await shot('briefing');
  await map.getByRole('radio', { name: isMobile ? 'Map' : 'List' }).check();
  const again = await map.getByRole('listitem').allInnerTexts();
  const flat = (texts: string[]) => texts.map((text) => text.replace(/\s+/g, ' ').trim());
  expect(flat(again)).toEqual(flat(facts));
  await screenIsSound(page);
  await shot('briefing-other-view');
  await page.getByRole('button', { name: 'Not now' }).click();
  await expect(page.getByRole('region', { name: /Next move/ })).toHaveCount(0);
  await page.reload();
  await expect(map).toBeVisible();
  await expect(page.getByRole('region', { name: /Next move/ })).toHaveCount(0);

  await map.getByRole('link', { name: /Check and change the parts/ }).click();
  await expect(page.getByRole('heading', { name: 'Battle plan' })).toBeVisible();
  await page.getByRole('radio', { name: 'List' }).check();
  await expect(page.getByText('4 parts are waiting for your check.')).toBeVisible();
  const part = (name: string) => page.getByRole('article', { name, exact: true });
  await screenIsSound(page);
  await shot('structure');
  await part('Specific objective 1')
    .getByRole('button', { name: /^This is right/ })
    .click();
  await expect(page.getByText('Specific objective 1 is confirmed.')).toBeFocused();
  await expect(page.getByText('3 parts are waiting for your check.')).toBeVisible();

  // What a change touches is said before it is saved.
  await part('Specific objective 1').getByRole('button', { name: /^Edit/ }).click();
  const form = page.getByRole('form', { name: 'Edit: Specific objective 1' });
  await expect(form).toContainText('please look at these again:');
  await expect(form.getByRole('listitem').filter({ hasText: 'Research question' })).toBeVisible();
  await form.getByLabel('Text', { exact: true }).fill('To measure the walk to water in minutes.');
  await screenIsSound(page);
  await shot('structure-edit');
  await form.getByRole('button', { name: 'Save' }).click();
  await expect(page.getByText('Specific objective 1 is saved.')).toBeFocused();
  const dated = page.getByRole('region', { name: 'Look at these again' });
  await expect(dated).toContainText('“To measure the walk to water in minutes.” has changed.');
  await screenIsSound(page);
  const question = dated.getByRole('button', { name: /still right: How far do people walk/ });
  await question.click();
  await expect(page.getByText('is right as it is.')).toBeFocused();
  await expect(question).toHaveCount(0);

  // A part that is missing is added, and linked, and then the gap is gone.
  const gap = 'Nothing says how this objective will be analysed.';
  await expect(part('Specific objective 1')).toContainText(gap);
  await page.getByRole('button', { name: 'Add a part' }).click();
  await page.getByLabel('What is it?').selectOption('Analysis');
  await page.getByRole('button', { name: 'Save' }).click();
  await expect(problem(page)).toContainText('Write the text.');
  await page.getByLabel('Text', { exact: true }).fill('We compare the mean walk of each village.');
  await page.getByRole('button', { name: 'Save' }).click();
  await expect(page.getByText('Analysis is added.')).toBeFocused();
  await part('Analysis')
    .getByRole('button', { name: /^Add a link/ })
    .click();
  await page.getByLabel('Other part').selectOption('Specific objective 1');
  await page.getByRole('button', { name: 'Add this link' }).click();
  await expect(page.getByText('The link is added.')).toBeFocused();
  await expect(part('Analysis')).toContainText('Supports: Specific objective 1');
  await expect(part('Specific objective 1')).not.toContainText(gap);
  await page.getByRole('radio', { name: 'Map' }).check();
  await screenIsSound(page);
  await shot('structure-map');
  await page.getByRole('radio', { name: 'List' }).check();

  await part('Specific objective 2')
    .getByRole('button', { name: /^Remove/ })
    .click();
  await expect(page.getByRole('button', { name: 'Keep it' })).toBeFocused();
  await page.getByRole('button', { name: 'Remove this part' }).click();
  await expect(page.getByText('Specific objective 2 is removed from your plan.')).toBeFocused();
  const study = await api(page, 'GET', `/${project}/research`);
  expect(study.components).toHaveLength(4);
});
