import 'fake-indexeddb/auto';
import { beforeEach, expect, test, vi } from 'vitest';
import {
  belongsTo,
  type Draft,
  drop,
  keep,
  leftBehind,
  mine,
  takeOver,
  whenOthersClose,
} from './device-store';

const draft = (key: string, user = 'amina', at = '1'): Draft => ({
  ...{ key, user, at, page: 'closed', project: 'p', document: 'd', section: 's' },
  ...{ text: { heading: key, level: 1, blocks: [] }, base: { heading: '', level: 1, blocks: [] } },
  ...{ version: 1, tried: [] },
});
const keys = async () => (await mine('drafts')).map((d) => d.key);

beforeEach(async () => {
  await belongsTo(undefined);
  await belongsTo('amina');
});

test('keeps, replaces and drops', async () => {
  await keep('drafts', draft('a'));
  await keep('drafts', { ...draft('a'), version: 2 });
  expect(await mine('drafts')).toMatchObject([{ key: 'a', version: 2 }]);
  await drop('drafts', 'a');
  expect(await keys()).toEqual([]);
});

test('the next person finds nothing, and neither does the first one afterwards', async () => {
  await keep('drafts', draft('a'));
  await belongsTo('baraka');
  expect(await keys()).toEqual([]);
  await belongsTo('amina');
  expect(await keys()).toEqual([]);
});

test('signing in again as the same person loses nothing', async () => {
  await keep('drafts', draft('a'));
  await belongsTo('amina');
  expect(await keys()).toEqual(['a']);
});

test('text written just after signing out is not kept', async () => {
  await belongsTo(undefined);
  await keep('drafts', draft('late'));
  await belongsTo('amina');
  expect(await keys()).toEqual([]);
});

test('text left behind goes to one page only, newest first', async () => {
  await keep('drafts', draft('a', 'amina', '1'));
  await keep('drafts', draft('b', 'amina', '2'));
  const [newest, older] = await leftBehind('d');
  expect([newest?.key, older?.key]).toEqual(['b', 'a']);
  expect(await leftBehind('another')).toEqual([]);
  const both = await Promise.all([
    takeOver(newest as Draft, 'x', 'page 1'),
    takeOver(newest as Draft, 'y', 'page 2'),
  ]);
  expect(both.filter(Boolean)).toHaveLength(1);
  expect(await keys()).toEqual(['a', 'x']);
});

test('a page that is just closing is waited for, and one that stays open is not', async () => {
  await keep('drafts', { ...draft('a'), page: 'closing' });
  await keep('drafts', { ...draft('b'), page: 'open' });
  await keep('drafts', { ...draft('c'), page: 'mine' });
  const ends = new Promise<void>((done) => setTimeout(done, 200));
  const request = vi.fn(async (name: string, how: { signal: AbortSignal }, then: () => boolean) => {
    if (name === 'brains-closing') await ends;
    else {
      await new Promise((_, stop) => {
        how.signal.addEventListener('abort', () => stop(how.signal.reason));
      });
    }
    return then();
  });
  vi.stubGlobal('navigator', { ...navigator, locks: { request } });
  expect((await leftBehind('d', 'mine')).map((d) => d.key)).toEqual(['a']);
  vi.unstubAllGlobals();
});

test('once a page is known to have closed, its text is found however busy the browser is', async () => {
  await keep('drafts', { ...draft('a'), page: 'slow' });
  await keep('drafts', { ...draft('b'), page: 'me' });
  let leave = () => {};
  // Tells that the page closed, and never answers a later question in time.
  const request = vi.fn((_name: string, _how: object, then: () => void) => {
    if (request.mock.calls.length > 1) return Promise.reject(new Error('too late'));
    leave = then;
    return Promise.resolve();
  });
  vi.stubGlobal('navigator', { ...navigator, locks: { request } });
  const told = vi.fn();
  await whenOthersClose('d', 'me', told, new AbortController().signal);
  expect(request.mock.calls.map(([name]) => name)).toEqual(['brains-slow']);
  expect(await leftBehind('d', 'me')).toEqual([]);
  leave();
  expect(told).toHaveBeenCalledOnce();
  expect((await leftBehind('d', 'me')).map((d) => d.key)).toEqual(['a']);
  vi.unstubAllGlobals();
});

test('text that another tab wrote for someone else is never read', async () => {
  const db = await new Promise<IDBDatabase>((done) => {
    const ask = indexedDB.open('brains', 1);
    ask.onsuccess = () => done(ask.result);
  });
  await new Promise<void>((done) => {
    const step = db.transaction('drafts', 'readwrite');
    step.objectStore('drafts').put(draft('b', 'baraka'));
    step.oncomplete = () => done();
  });
  expect(await keys()).toEqual([]);
});
