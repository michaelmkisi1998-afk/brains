import { readFileSync } from 'node:fs';
import { expect, type Page, test } from '@playwright/test';
import {
  api,
  enlist,
  newDocument,
  newEmail,
  newProject,
  problem,
  screenIsSound,
  write,
} from './help';
import { unzip } from './open-files';

test.describe.configure({ timeout: 240_000 });

async function study(page: Page, name: string) {
  await enlist(page, newEmail(name));
  const project = await newProject(page);
  const made = await newDocument(page, project, 'Introduction', 'Methods');
  const [first, second] = made.sections as [string, string];
  await write(page, made.place, first, 'Dirty water is common in the invented villages.');
  await write(page, made.place, second, 'We ask every tenth house.');
  return { ...made, project, first };
}
const add = (page: Page, project: string, ...comments: string[]) =>
  api(page, 'POST', `/${project}/orders`, { items: comments.map((comment) => ({ comment })) });
const comment = (page: Page, n: number) => page.getByRole('article', { name: `Comment ${n}` });

test('comments are pasted, checked, answered and sent back', async ({ page, isMobile }, info) => {
  const { project } = await study(page, 'orders');
  const shot = (name: string) =>
    page.screenshot({ path: info.outputPath(`${name}.png`), fullPage: true });
  await page.goto(`/projects/${project}/feedback`);
  await expect(page.getByText('No comments yet.')).toBeVisible();
  await screenIsSound(page);
  await page.getByRole('button', { name: /Make the response files/ }).click();
  await expect(problem(page)).toContainText('There are no comments yet');

  await page.getByRole('button', { name: /Paste comments/ }).click();
  await page.getByRole('button', { name: 'Separate them' }).click();
  await expect(problem(page).filter({ hasText: 'Paste at least one comment.' })).toBeVisible();
  await page
    .getByLabel('Comments from your supervisor')
    .fill(
      '1. Say how big the problem is.\n2. Give the reason\n3. for every tenth house.\n4. Drop me.',
    );
  await page.getByRole('button', { name: 'Separate them' }).click();
  await expect(page.getByText('We found 4 comments.')).toBeVisible();
  await page.getByRole('button', { name: 'Join with the one above: New comment 3' }).click();
  await expect(page.getByLabel('New comment 2', { exact: true })).toHaveValue(
    'Give the reason for every tenth house.',
  );
  await page.getByRole('button', { name: 'Remove: New comment 3' }).click();
  await page.getByLabel('Section it is about, New comment 1').selectOption('Introduction');
  await page.getByLabel(/Date you received them/).fill('2026-12-01');
  await screenIsSound(page);
  await shot('orders-check');
  await page.getByRole('button', { name: 'Save 2 comments' }).click();
  await expect(page.getByText('2 comments are added.')).toBeFocused();
  await expect(problem(page)).toHaveCount(0);
  await expect(comment(page, 1)).toContainText('about Introduction · received 1 Dec 2026');

  // An answer is a change and a reply, and both are decided on the same page as every solution.
  await comment(page, 1)
    .getByRole('button', { name: /^Prepare an answer/ })
    .click();
  const green = page.getByRole('button', { name: /Approve/ });
  await expect(green).toBeVisible({ timeout: 40_000 });
  await expect(page.getByText('This changes the text of “Introduction” and')).toContainText(
    'reply to comment 1',
  );
  await screenIsSound(page);
  await shot('orders-solution');
  await green.click();
  await expect(page.getByText('1 section and 1 reply updated.')).toBeVisible();
  await page.getByRole('link', { name: 'Back to the comments' }).click();
  await expect(comment(page, 1)).toContainText('I have now said how big the problem is.');
  await comment(page, 1).getByText('What changed', { exact: true }).click();
  await expect(comment(page, 1)).toContainText('nobody has counted them yet');
  await comment(page, 1)
    .getByRole('button', { name: /^Mark as resolved/ })
    .click();
  await expect(page.getByText('Comment 1 is resolved.')).toBeFocused();

  // Without a reply, the form asks for one first.
  await comment(page, 2)
    .getByRole('button', { name: /^Mark as resolved/ })
    .click();
  await expect(page.getByLabel('Your reply')).toBeFocused();
  await page.getByRole('button', { name: 'Save and mark as resolved' }).click();
  await expect(problem(page)).toContainText('A resolved comment needs a reply.');
  await screenIsSound(page);
  await page.getByRole('button', { name: 'Cancel' }).click();
  await expect(page.getByText('1 open, 1 resolved')).toBeVisible();
  await expect(page.getByRole('article').first()).toContainText('Comment 2');
  await shot('orders');

  await page.getByRole('button', { name: /Make the response files/ }).click();
  const ready = page.getByText('The response files are ready.');
  await expect(page.getByText('Making the table and the coloured copy.')).toBeVisible();
  await expect(ready).toBeVisible({ timeout: 150_000 });
  await expect(page.getByText('1 of 2 comments is still open.')).toBeVisible();
  await screenIsSound(page);
  await shot('orders-response');
  await expect(page.getByRole('button', { name: /^Download (Word|PDF): / })).toHaveCount(4);
  if (isMobile) return;
  const saving = page.waitForEvent('download');
  await page.getByRole('button', { name: /^Download Word: The response table/ }).click();
  const file = unzip(readFileSync(await (await saving).path()));
  expect(file.get('word/document.xml')?.toString()).toContain('Say how big the problem is.');
});

test('a comment is edited, also when it was changed somewhere else', async ({ page }) => {
  const { project } = await study(page, 'edit');
  const { items } = await add(page, project, 'Say how many houses you chose.');
  await page.goto(`/projects/${project}/feedback`);
  await comment(page, 1).getByRole('button', { name: 'Edit: Comment 1' }).click();
  await page.getByLabel('Your reply').fill('We chose 150.');
  const body = { comment: 'Say how many houses, please.', section_id: null, received_on: null };
  await api(page, 'PUT', `/${project}/orders/${items[0].id}`, { ...body, reply: null }, 1);
  await page.getByRole('button', { name: 'Save', exact: true }).click();
  await expect(problem(page)).toContainText('This was changed somewhere else');
  await expect(comment(page, 1).getByRole('blockquote')).toHaveText('Say how many houses, please.');
  await expect(page.getByLabel('Your reply')).toHaveValue('We chose 150.');
  await page.getByRole('button', { name: 'Save', exact: true }).click();
  await expect(page.getByText('Comment 1 is saved.')).toBeFocused();
  await expect(comment(page, 1)).toContainText('We chose 150.');

  await comment(page, 1)
    .getByRole('button', { name: /^Mark as resolved/ })
    .click();
  await expect(page.getByText('Comment 1 is resolved.')).toBeFocused();
  await add(page, project, 'Say how many houses you chose.');
  await page.reload();
  await expect(comment(page, 2)).toContainText(
    'This is like comment 1, which you already resolved.',
  );
  await screenIsSound(page);
  await comment(page, 1).getByRole('button', { name: 'Reopen: Comment 1' }).click();
  await expect(page.getByText('Comment 1 is open again.')).toBeFocused();
});

test('another researcher cannot open the checks, the comments or the plan', async ({
  page,
  browser,
}) => {
  const { project } = await study(page, 'mine');
  await add(page, project, 'A private comment.');
  const context = await browser.newContext();
  const stranger = await context.newPage();
  await enlist(stranger, newEmail('stranger'), 'Baraka Mfano');
  for (const path of ['audit', 'mock-exam', 'feedback', 'structure']) {
    await stranger.goto(`/projects/${project}/${path}`);
    await expect(stranger.getByRole('heading', { name: 'Position not found' })).toBeVisible();
    await expect(stranger.getByText('A private comment.')).toHaveCount(0);
  }
  await context.close();
});
