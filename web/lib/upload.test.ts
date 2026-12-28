import { afterEach, expect, test, vi } from 'vitest';
import { api } from './api';
import type { Upload } from './device-store';
import { digest, faultIn, finish, type Progress, titleFrom } from './upload';

afterEach(() => vi.restoreAllMocks());

test.each([
  ['a.docx', 5, undefined],
  ['A.PDF', 5, undefined],
  ['a.doc', 5, 'oldWord'],
  ['a.docx.exe', 5, 'wrongType'],
  ['docx', 5, 'wrongType'],
  ['a.pdf', 50 * 1024 * 1024, undefined],
  ['a.pdf', 50 * 1024 * 1024 + 1, 'tooLarge'],
  ['a.pdf', 0, 'blank'],
])('%s with %d bytes: %s', (name, size, fault) => {
  expect(faultIn({ name, size })).toBe(fault);
});

test('a title from a file name', () => {
  expect(titleFrom('My_proposal v1.2.docx')).toBe('My proposal v1.2');
});

test('the known SHA-256 of "abc"', async () => {
  const bytes = new TextEncoder().encode('abc');
  const blob = { arrayBuffer: async () => bytes } as unknown as Blob;
  expect(await digest(blob)).toBe(
    'ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad',
  );
});

const thing: Upload = {
  ...{ key: 'f', user: 'u', project: 'p', name: 'a.pdf', title: 'A', kind: 'other', sent: true },
};
const answer = (data: unknown) => ({ data, response: new Response() }) as never;
const go = async (...statuses: string[]) => {
  vi.useFakeTimers();
  const seen: Partial<Progress>[] = [];
  const next = async () => answer({ status: statuses.shift(), reason: 'Bad file' });
  vi.spyOn(api, 'GET').mockImplementation(next as never);
  const post = vi
    .spyOn(api, 'POST')
    .mockImplementation((async (path: string) =>
      path.endsWith('/complete') ? next() : answer({ id: 'd' })) as never);
  const ending = finish(thing, {
    show: (p) => seen.push(p),
    signal: new AbortController().signal,
  });
  await vi.runAllTimersAsync();
  vi.useRealTimers();
  return { ending: await ending, steps: seen.map((p) => p.step).filter(Boolean), post };
};

test('goes on after the page was closed during the check', async () => {
  const { ending, steps } = await go('scanning', 'scanning', 'scanning', 'clean');
  expect(ending).toEqual({ document: { id: 'd' } });
  expect(steps).toEqual(['checking', 'reading']);
});

test('goes on when the check ended while nobody looked', async () => {
  const { ending, post } = await go('clean');
  expect(ending).toEqual({ document: { id: 'd' } });
  expect(post).toHaveBeenCalledTimes(1);
});

test('gives the reason for a refused file, and starts no document', async () => {
  const { ending } = await go('scanning', 'scanning', 'rejected');
  expect(ending).toEqual({ refused: 'Bad file' });
});

test('asks for the file again if it never arrived', async () => {
  vi.spyOn(api, 'GET').mockResolvedValue(answer({ status: 'waiting' }));
  const watch = { show: () => {}, signal: new AbortController().signal };
  expect(await finish({ ...thing, sent: false }, watch)).toEqual({ cut: true });
});

test('what HQ switched off is told at once', async () => {
  const off = { type: 'switched_off', title: 'Off for a short time' };
  const get = vi
    .spyOn(api, 'GET')
    .mockResolvedValue({ error: off, response: new Response('', { status: 503 }) } as never);
  const watch = { show: () => {}, signal: new AbortController().signal };
  await expect(finish(thing, watch)).rejects.toMatchObject(off);
  expect(get).toHaveBeenCalledTimes(1);
});
