import { expect, test } from 'vitest';
import { ask, Refusal } from './api';

const answer = (status: number, error?: unknown) =>
  Promise.resolve({ data: 'yes', error, response: new Response(null, { status }) });

test('gives the answer', async () => {
  expect(await ask(answer(200))).toBe('yes');
});

test('shows what the server said and what to do', async () => {
  const problem = { type: 'x', title: 'T', detail: 'D.', action: 'A.', request_id: 'r' };
  await expect(ask(answer(409, problem))).rejects.toMatchObject({
    type: 'x',
    title: 'T',
    detail: 'D. A.',
    code: '',
  });
});

test('shows a code only when it was our fault', async () => {
  await expect(ask(answer(500, { request_id: 'r' }))).rejects.toMatchObject({ code: 'r' });
  await expect(ask(answer(502, 'Bad Gateway'))).rejects.toBeInstanceOf(Refusal);
  await expect(ask(answer(502, 'Bad Gateway'))).rejects.toMatchObject({
    detail: expect.stringContaining('try again'),
  });
});

test('what HQ switched off is no fault, so it has no code', async () => {
  const problem = { type: 'switched_off', title: 'Off just now', detail: 'Safe', action: 'Wait.' };
  const refused = ask(answer(503, { ...problem, request_id: 'r' })).catch((e) => e);
  expect(await refused).toMatchObject({ code: '', inFull: 'Off just now. Safe. Wait.' });
});

test('says so when there is no connection', async () => {
  await expect(ask(Promise.reject(new TypeError('failed')))).rejects.toMatchObject({
    type: 'offline',
  });
});
