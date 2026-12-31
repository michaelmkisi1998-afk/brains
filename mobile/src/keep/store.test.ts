import { afterEach, beforeEach, expect, it } from 'vitest';
import { Base, FORM } from './base-for-tests';
import { join } from './join';
import { Handset, Program } from './phone-for-tests';
import type { Database } from './ports';
import { Sync } from './sync';
import { Vault } from './vault';

let handset: Handset;
let program: Program;
beforeEach(() => {
  handset = new Handset();
  program = new Program(handset, new Base());
});
afterEach(() => {
  program.close();
  handset.throwAway();
});
const draft = (id: string) => ({
  ...{ id, seat: 'operator-1', form: FORM, language: 'en' },
  started_at: '2026-12-31T08:00:00+03:00',
});
async function ready() {
  const vault = await Vault.open(program.phone);
  await join(program.phone, vault.store, 'ABCDE-23456');
  await new Sync(program.phone, vault).run();
  return vault;
}

it('never lets one piece of work slip into another', async () => {
  const { store } = await ready();
  await Promise.all(['a', 'b', 'c'].map((id) => store.start(draft(id))));
  const said: string[] = [];
  const real = (store as unknown as { db: Database }).db;
  const heard =
    <T extends unknown[], R>(work: (sql: string, ...values: T) => Promise<R>) =>
    async (sql: string, ...values: T) => {
      said.push(sql.trim().split(/\s/)[0] as string);
      await new Promise((go) => setTimeout(go, 1)); // Time for others to push in.
      return work(sql, ...values);
    };
  Object.assign(store, {
    db: { exec: heard(real.exec), run: heard(real.run), all: heard(real.all) },
  });
  await Promise.all([
    ...['a', 'b', 'c'].map((id) => store.saveDraft(id, { consent: true, answers: {} }, 'sw')),
    ...[store.forms(), store.drafts(), store.discardDraft('a')],
  ]);
  const save = 'BEGIN SELECT UPDATE DELETE COMMIT';
  const drop = 'BEGIN DELETE DELETE COMMIT';
  expect(said.join(' ')).toBe([save, save, save, 'SELECT SELECT', drop].join(' '));
});

it('takes back a whole piece of work when one part fails', async () => {
  const { store } = await ready();
  await store.start(draft('a'));
  const file = { name: 'f', question: 'picture', sha256: 'x', type: 'jpeg', bytes: 1 } as const;
  const before = await store.draft('a');
  const bad = { ...file, bytes: null as unknown as number };
  const next = { consent: true, answers: { village: 'Bahi' } };
  await expect(store.saveDraft('a', next, 'sw', bad)).rejects.toThrow('NOT NULL');
  expect(await store.draft('a')).toEqual(before);
  await store.saveDraft('a', next, 'sw');
  expect((await store.draft('a'))?.filled).toEqual(next);
});

it('finishes once, however often it is asked', async () => {
  const { store } = await ready();
  await store.start(draft('a'));
  const { ciphers } = program.phone;
  const end = (village: string) =>
    store.finish('a', { consent: true, answers: { village } }, new Date(), '1', ciphers);
  await Promise.all([end('Bahi'), end('Kondoa')]);
  await end('Kondoa');
  const [only, ...more] = await store.nextRecords('operator-1', 50, 1e6, []);
  expect([more, JSON.parse(only?.text ?? '').answers.village]).toEqual([[], 'Bahi']);
  await expect(store.saveDraft('a', { consent: true, answers: {} }, 'en')).rejects.toThrow('gone');
});

it('keeps the forms and the drafts for the next start', async () => {
  const { store } = await ready();
  await store.start(draft('a'));
  program.close();
  program = new Program(handset, new Base());
  const again = await Vault.open(program.phone);
  expect(await again.store.drafts()).toHaveLength(1);
  expect(await again.store.forms()).toMatchObject([{ title: 'House', ready: 1, target: 30 }]);
});
