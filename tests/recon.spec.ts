import { expect, type Page, test } from '@playwright/test';
import {
  api,
  documentOf,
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

const FIRST = 'Dirty water is common in the invented villages.';
const BETTER = 'It touches many families, and nobody has counted them yet.';
const WEAK = 'The size of the problem is missing';

/** A project with one document that has something to find in it. */
async function study(page: Page, name: string) {
  await enlist(page, newEmail(name));
  const project = await newProject(page);
  const made = await newDocument(page, project, 'Statement of the problem', 'Objectives');
  const [first, second] = made.sections as [string, string];
  const more = Array.from({ length: 6 }, (_, n) => `This is paragraph ${n + 2} of the problem.`);
  await write(page, made.place, first, FIRST, ...more);
  await write(page, made.place, second, 'To describe the wells.', 'How far is the nearest well?');
  return { ...made, project, first, document: documentOf(made.place) };
}
const paper = (page: Page, side: 'Before' | 'After') =>
  page.getByRole('region', { name: `${side}: Statement of the problem` });
const green = (page: Page) => page.getByRole('button', { name: /Approve/ });

test('from a check to an approved fix, and back again', async ({ page, isMobile }, info) => {
  const { project, editor } = await study(page, 'recon');
  const shot = (name: string) =>
    page.screenshot({ path: info.outputPath(`${name}.png`), fullPage: true });

  await page.goto(`/projects/${project}`);
  const next = page.getByRole('region', { name: /Next move/ });
  await expect(next).toContainText('“My proposal” has not been checked yet.');
  await screenIsSound(page);
  await shot('briefing-first');
  await next.getByRole('link', { name: /Run recon/ }).click();
  await expect(page.getByText('This document has not been checked yet.')).toBeVisible();
  await screenIsSound(page);
  await page.getByRole('button', { name: /Start the check/ }).click();
  await expect(page.getByText('Recon under way.')).toBeVisible();
  await expect(page.getByText(/^Holding position|^Step \d of \d+: checking /)).toBeVisible();
  await expect(page.getByText(/^Last check: .*, on version/)).toBeVisible({ timeout: 60_000 });

  // The list, and then the weak point: beside it, or as a page of its own on a phone.
  await expect(page.getByRole('list', { name: /Open weak points/ })).toContainText('Critical 1');
  const point = page.getByRole('button', { name: `Critical: ${WEAK}` });
  await screenIsSound(page);
  await shot('recon-list');
  await point.click();
  const title = page.getByRole('heading', { name: WEAK });
  if (isMobile) {
    await expect(title).toBeFocused();
    await expect(point).toBeHidden();
    await page.goBack();
    await expect(point).toBeFocused();
    await point.click();
  }
  const detail = page.getByRole('article', { name: WEAK });
  await expect(detail).toContainText('Definite error');
  await expect(detail).toContainText('Statement of the problem, paragraph 1');
  await screenIsSound(page);
  await shot('recon-detail');

  await detail.getByRole('button', { name: /See the fix/ }).click();
  await expect(green(page)).toBeVisible({ timeout: 40_000 });
  await expect(page.getByText('Nothing has changed yet.')).toBeVisible();
  if (isMobile) await page.getByRole('button', { name: 'Before', exact: true }).click();
  await expect(paper(page, 'Before')).toContainText(FIRST);
  await expect(paper(page, 'Before').locator('del')).toHaveCount(0);
  if (isMobile) await page.getByRole('button', { name: 'After', exact: true }).click();
  await expect(paper(page, 'After').locator('ins')).toHaveText(BETTER);
  await expect(paper(page, 'After')).toContainText('5 paragraphs without a change');
  await screenIsSound(page);
  await shot('solution');

  // Nothing is chosen in advance, so Enter does nothing.
  await page.keyboard.press('Enter');
  await expect(green(page)).toBeVisible();

  await page.getByRole('button', { name: /^Adjust/ }).click();
  const text = page.getByLabel('Paragraph 1');
  await expect(text).toHaveValue(`${FIRST} ${BETTER}`);
  await text.fill(`${FIRST} Nobody has counted the families.`);
  await screenIsSound(page);
  await shot('solution-adjust');
  await page.getByRole('button', { name: 'Keep my wording' }).click();
  await expect(page.getByText('Your wording is kept.')).toBeVisible();
  await expect(paper(page, 'After').locator('ins')).toHaveText('Nobody has counted the families.');
  await expect(page.getByText('You edited this text.')).toBeVisible();

  await green(page).click();
  await expect(page.getByText('Green light confirmed. 1 section updated.')).toBeVisible();
  await screenIsSound(page);
  await shot('solution-applied');
  await page.getByRole('link', { name: 'Back to the weak point' }).click();
  await expect(detail).toContainText('This weak point is gone.', { timeout: 40_000 });
  await expect(page.getByText('You changed the text after this check')).toBeVisible();
  await shot('recon-gone');
  await detail.getByRole('button', { name: 'Mark as resolved' }).click();
  await expect(page.getByText('Marked as resolved.')).toBeFocused();
  await expect(detail.getByRole('button', { name: 'Reopen' })).toBeVisible();
  await detail.getByRole('link', { name: 'Open this section' }).click();
  await expect(page).toHaveURL(new RegExp(`${editor}#`));
  await expect(page.getByRole('textbox', { name: /^Text of/ })).toContainText(
    'Nobody has counted the families.',
  );
});

test('an approval is undone, and newer text is not lost by it', async ({ page }) => {
  const { project, place, first, document } = await study(page, 'undo');
  const [issue] = await runRecon(page, place);
  await page.goto(`/projects/${project}/audit?document=${document}&issue=${issue.id}`);
  await page.getByRole('button', { name: /See the fix/ }).click();
  await green(page).click({ timeout: 40_000 });
  await page.getByRole('button', { name: /^Fall back/ }).click();
  await expect(page.getByText('Your text is back to how it was')).toBeVisible();
  await expect(page.getByRole('button', { name: /^Fall back/ })).toHaveCount(0);

  // A second one, and then somebody writes on.
  const { id } = await api(page, 'POST', `/${project}/issues/${issue.id}/solution`);
  await page.goto(`/projects/${project}/solutions/${id}?document=${document}`);
  await green(page).click({ timeout: 40_000 });
  await expect(page.getByText('Green light confirmed.')).toBeVisible();
  await write(page, place, first, 'Written after the approval.');
  await page.getByRole('button', { name: /^Fall back/ }).click();
  await expect(problem(page)).toContainText('This was changed again after you approved it');
  await screenIsSound(page);
  await page.getByRole('button', { name: 'Undo anyway' }).click();
  await expect(page.getByText('Your text is back to how it was')).toBeVisible();
  const now = await api(page, 'GET', `${place}/sections/${first}`);
  expect(now.blocks[0].runs[0].text).toBe(FIRST);
});

test('a solution is turned down, and one that is too old is prepared again', async ({
  page,
}, info) => {
  const { project, place, first, document } = await study(page, 'reject');
  const [issue] = await runRecon(page, place);
  const { id } = await api(page, 'POST', `/${project}/issues/${issue.id}/solution`);
  await page.goto(`/projects/${project}/solutions/${id}?document=${document}`);
  await page.getByRole('button', { name: /^Negative/ }).click({ timeout: 40_000 });
  const why = page.getByLabel(/What was wrong with it/);
  await expect(why).toBeFocused();
  await why.fill('Too vague.');
  await screenIsSound(page);
  await page.getByRole('button', { name: 'Reject, and prepare another' }).click();
  await expect(page).not.toHaveURL(new RegExp(id));
  await expect(green(page)).toBeVisible({ timeout: 40_000 });
  expect((await api(page, 'GET', `/${project}/solutions/${id}`)).reject_reason).toBe('Too vague.');

  await write(page, place, first, 'This was written while the solution waited.');
  await green(page).click();
  await expect(page.getByRole('heading', { name: /^Intel is out of date/ })).toBeVisible();
  await expect(green(page)).toHaveCount(0);
  await screenIsSound(page);
  await page.screenshot({ path: info.outputPath('out-of-date.png'), fullPage: true });
  await page.getByRole('button', { name: 'Prepare again' }).click();
  await expect(paper(page, 'After')).toContainText('This was written while the solution waited.', {
    timeout: 40_000,
  });
  await expect(green(page)).toBeVisible();
});

test('a practice score says where each mark was lost', async ({ page, isMobile }, info) => {
  const { project, place } = await study(page, 'inspection');
  await page.goto(`/projects/${project}/mock-exam`);
  await page.getByRole('button', { name: /Mark my document/ }).click();
  await expect(problem(page)).toContainText('Run Recon first');
  await screenIsSound(page);
  const go = page.getByRole('link', { name: 'Go to Recon' });
  await expect(go).toHaveAttribute('href', /\/audit\?document=/);
  await runRecon(page, place);
  await page.reload();
  await page.getByRole('button', { name: /Mark my document/ }).click();
  await expect(page.getByText('Inspection under way.')).toBeVisible();
  const label = page.getByText('Practice score, not a university mark');
  await expect(label).toBeVisible({ timeout: 40_000 });
  const size = (e: Element) => getComputedStyle(e).fontSize;
  expect(await label.evaluate(size)).toBe(await page.locator('h1').evaluate(size));
  await expect(page.getByRole('heading', { name: 'Not counted yet' })).toBeVisible();
  await screenIsSound(page);
  await page.screenshot({ path: info.outputPath('inspection.png'), fullPage: true });
  const fix = page.getByRole('region', { name: 'Fix these first' });
  await expect(fix).toContainText('3 marks lost');
  await fix.getByRole('link', { name: /Open the weak point/ }).click();
  await expect(page.getByRole('heading', { name: WEAK })).toBeVisible();

  // Every area is at most two clicks away, by keyboard too, and the document goes along.
  const inside = page.getByRole('navigation', { name: 'Pages in Recon' });
  await inside.getByRole('link', { name: /Orders/ }).press('Enter');
  await expect(page.getByRole('heading', { name: 'Orders', level: 1 })).toBeVisible();
  const tabs = page.getByRole('navigation', { name: 'Areas of this project' });
  await expect(tabs.getByRole('link')).toHaveCount(5);
  await tabs.getByRole('link', { name: isMobile ? /Export/ : /Export my work/ }).click();
  await expect(page.getByRole('heading', { name: 'Extraction', level: 1 })).toBeVisible();
  await tabs.getByRole('link', { name: /Dossier/ }).click();
  await expect(page.getByRole('link', { name: /My proposal/ })).toBeVisible();
  await screenIsSound(page);
});

test('a check in progress says which step it is at', async ({ page }, info) => {
  const { project, place } = await study(page, 'steps');
  await runRecon(page, place);
  const found = await api(page, 'GET', `${place}/recon`);
  const audit = { ...found.audit, status: 'running', done: 2, steps: 9, now: 'Methods' };
  await page.route('**/recon', (route) => route.fulfill({ json: { audit, issues: [] } }));
  await page.goto(`/projects/${project}/audit`);
  await expect(page.getByText('Step 3 of 9: checking Methods')).toBeVisible();
  await expect(page.getByText('You can leave this page.')).toBeVisible();
  await expect(page.getByRole('button', { name: /Run recon/i })).toHaveCount(0);
  await screenIsSound(page);
  await page.screenshot({ path: info.outputPath('recon-running.png'), fullPage: true });
});

test('when the AI rests, the pages say so and never speak of money', async ({ page }, info) => {
  const { project, place } = await study(page, 'resting');
  await runRecon(page, place);
  let ai = { ready: false, used_percent: 100 };
  await page.route('**/api/v1/me/ai', (route) => route.fulfill({ json: ai }));
  await page.goto(`/projects/${project}/audit`);
  await expect(page.getByText('You have used this month’s checks.').first()).toBeVisible();
  await expect(page.getByRole('button', { name: /Start the check|newest text/ })).toHaveCount(0);
  await expect(page.locator('main')).not.toContainText(/\$|dollar|money|cost/i);
  await screenIsSound(page);
  await page.screenshot({ path: info.outputPath('resting.png'), fullPage: true });
  ai = { ready: false, used_percent: 0 };
  await page.goto(`/projects/${project}/mock-exam`);
  await expect(page.getByText('not available just now')).toBeVisible();
  await expect(page.getByRole('button', { name: /Mark my document/ })).toHaveCount(0);
});
