import { afterEach, expect, test, vi } from 'vitest';
import { api, ask, Refusal } from './api';
import { pictureAt } from './blocks';
import { isLook, lookAt, served } from './look';

const ONE = '/api/v1/projects/{project_id}';
const call = vi.fn(async (_: Request) => Response.json({}));
const here = { fetch: call, baseUrl: 'http://localhost:3001' };
afterEach(() => call.mockClear());

test('a project that is looked at is read where nothing can be written', async () => {
  const path = { project_id: lookAt('one') };
  await ask(api.GET(ONE, { params: { path }, ...here }));
  expect(new URL(call.mock.calls[0]?.[0].url ?? '').pathname).toBe('/api/look/api/v1/projects/one');
  expect(pictureAt(lookAt('one'), 'p')).toBe('/api/look/api/v1/projects/one/pictures/p');
});

test('nothing but reading ever leaves the page', async () => {
  const params = { path: { project_id: lookAt('one'), document_id: 'd' } };
  const made = ask(
    api.POST('/api/v1/projects/{project_id}/documents/{document_id}/exports', {
      params,
      ...here,
    }),
  );
  await expect(made).rejects.toMatchObject({ type: 'look_only' });
  await expect(made).rejects.toBeInstanceOf(Refusal);
  expect(call).not.toHaveBeenCalled();
});

test('one’s own project stays where it was', async () => {
  await ask(api.GET(ONE, { params: { path: { project_id: 'one' } }, ...here }));
  expect(new URL(call.mock.calls[0]?.[0].url ?? '').pathname).toBe('/api/v1/projects/one');
  expect(served('/api/v1/projects/one')).toBe('/api/v1/projects/one');
  expect(isLook('one')).toBe(false);
  expect(isLook(undefined)).toBe(false);
});
