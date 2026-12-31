import { afterEach, beforeEach, expect, it, vi } from 'vitest';
import type { Json } from '../../../web/lib/form-rules';
import { Base, FORM, LIMITS } from './base-for-tests';
import type { Fields } from './call';
import { join, tokenOf, unfinished } from './join';
import { Handset, Program } from './phone-for-tests';
import type { Database, Reply } from './ports';
import { stamp } from './record';
import type { NewFile, Waiting } from './store';
import { Sync } from './sync';
import { Vault } from './vault';

const SEAT = 'operator-1';
/** The start of a JPEG and its end, with nothing to clean out of it. */
const photo = (n: number) =>
  new Uint8Array([0xff, 0xd8, 0xff, 0xdb, 0, 4, n >> 8, n & 255, 0xff, 0xd9]);

let handset: Handset;
let base: Base;
let program: Program;
let vault: Vault;
let sync: Sync;
beforeEach(async () => {
  handset = new Handset();
  base = new Base();
  await open();
  await join(program.phone, vault.store, 'ABCDE-23456');
  await sync.run();
  base.asked.length = 0;
});
afterEach(() => {
  vi.useRealTimers();
  program.close();
  handset.throwAway();
});

async function open(now?: () => Date) {
  program?.close();
  program = new Program(handset, base, undefined, now);
  vault = await Vault.open(program.phone);
  sync = new Sync(program.phone, vault);
}
async function record(village = 'Bahi', photos = 0, seat = SEAT): Promise<string> {
  const { store } = vault;
  const id = program.phone.ciphers.id();
  await store.start({ id, seat, form: FORM, language: 'en', started_at: stamp(new Date()) });
  const people: Json[] = [];
  let file: NewFile | undefined;
  for (let n = 0; n < photos; n++) {
    file = await vault.seal('face', photo(n), LIMITS.media_bytes);
    people.push({ face: file.sha256 });
    await store.saveDraft(id, { consent: true, answers: { village, people } }, 'en', file);
  }
  const { ciphers, version } = program.phone;
  await store.finish(
    id,
    { consent: true, answers: { village, people } },
    new Date(),
    version,
    ciphers,
  );
  return id;
}
const left = async () =>
  (await vault.store.records()).map(({ at_base, reason }) => [at_base, reason]);
const says = (body: Fields, status = 200, wait: number | null = null) => ({ status, body, wait });
/** The usual answer of the base, changed for the first record of a request. */
const change = (path: string, by: Fields) =>
  base.instead.set(path, (body) => {
    base.instead.delete(path);
    const real = (base as unknown as { answer: (...a: unknown[]) => [number, Fields] }).answer(
      ...[path, [...base.tokens.keys()][0], body],
    )[1];
    const [first, ...rest] = real.results as Fields[];
    return says({ results: [{ ...first, ...by }, ...rest] });
  });

it('sends the exact text that was stored, and then clears it', async () => {
  const id = await record('Bahi "kati" \u{1F600}');
  const [waiting] = await vault.store.nextRecords(SEAT, 50, 1e6, []);
  expect(await sync.run()).toMatchObject({ offline: false, checking: false, wait: 0, clock: 0 });
  expect(base.records.get(id)?.[0]?.text).toBe(waiting?.text);
  expect(await left()).toEqual([]);
});

it('keeps a record until the server says that it is complete', async () => {
  await record();
  change('/records', { complete: false });
  change('/records/standing', { complete: false });
  await sync.run();
  expect(await left()).toEqual([[1, null]]);
  await sync.run();
  expect(await left()).toEqual([]);
});

it('believes nothing that is said about another text, or in words that it does not know', async () => {
  for (const odd of [
    { sha256: '0'.repeat(64) },
    { status: 'archived' },
    { status: 'try_again' },
    { status: undefined },
    { media: 'none' },
    { id: null },
    { complete: 'yes' },
  ]) {
    const id = await record();
    change('/records', odd);
    // "complete" is not true here, so the record is at base, and waits for a clear word.
    if ('complete' in odd) change('/records/standing', odd);
    await sync.run();
    expect(await left(), JSON.stringify(odd)).toEqual([['complete' in odd ? 1 : 0, null]]);
    await sync.run();
    expect(await left()).toEqual([]);
    expect(base.records.get(id)).toHaveLength(1);
  }
});

it.each([
  ['a page of a café network', { status: 200, body: undefined }],
  ['a word without its list', { status: 200, body: { fine: true } }],
  [
    'a fault of the server',
    { status: 500, body: { type: 'our_fault', title: 'We hit a problem' } },
  ],
  ['a newer refusal', { status: 418, body: { type: 'teapot', title: 'Not today' } }],
])('keeps everything after %s', async (_, reply: Partial<Reply>) => {
  await record();
  base.instead.set('/records', () => reply);
  await sync.run();
  expect(await left()).toEqual([[0, null]]);
  const [seat] = await vault.store.seats();
  expect(seat?.trouble?.type).toBe((reply.body as Fields)?.type ?? 'unknown');
  base.instead.clear();
  await sync.run();
  expect(await left()).toEqual([]);
  expect((await vault.store.seats())[0]?.trouble).toBeNull();
});

it.each(['damaged', 'too_large', 'unknown_form', 'id_taken', 'a newer reason'])(
  'keeps a record that was refused as %s, and lets the others through',
  async (reason) => {
    await record();
    await record('Kondoa');
    const [{ id }, { id: other }] = (await vault.store.nextRecords(SEAT, 50, 1e6, [])) as [
      Waiting,
      Waiting,
    ];
    change('/records', { status: 'refused', reason });
    await sync.run();
    const shown = reason === 'a newer reason' ? 'refused' : reason;
    expect(await vault.store.records()).toMatchObject([{ id, at_base: 0, reason: shown }]);
    expect(base.records.has(other)).toBe(true);

    base.asked.length = 0;
    await sync.run();
    expect(base.asked, 'It waits for a person').toEqual(['GET /me']);
    await vault.store.tryAgain(id);
    await sync.run();
    expect(await left()).toEqual([]);
  },
);

it('deletes only what needs attention', async () => {
  const id = await record('Bahi', 1);
  await expect(vault.store.discardRecord(id)).rejects.toThrow('not_refused');
  change('/records', { status: 'refused', reason: 'damaged' });
  await sync.run();
  await vault.remove(await vault.store.discardRecord(id));
  expect([await left(), handset.files().sealed]).toEqual([[], []]);
});

it('keeps a photo that the server never asked for, even if the record is complete', async () => {
  await record('Bahi', 1);
  change('/records', { complete: true, media: [] });
  change('/records/standing', { complete: true, media: [] });
  await sync.run();
  expect(await left()).toEqual([[1, 'files_not_asked']]);
  expect(handset.files().sealed).toHaveLength(1);
});

it('keeps a photo that the server refused', async () => {
  const id = await record('Bahi', 2);
  base.instead.set('/media/confirm', (body) => {
    base.instead.clear();
    const file = base.records.get(id)?.[0]?.media.find((one) => one.sha256 === body.sha256);
    if (file) file.state = 'refused';
    return undefined;
  });
  await sync.run();
  expect(await left()).toEqual([[1, 'file_refused']]);
  expect(base.stored.size, 'The other photo went on').toBe(2);
  expect(handset.files().sealed).toHaveLength(2);
});

it.each([413, 422])('sets a photo aside that the server does not take: %s', async (status) => {
  await record('Bahi', 1);
  base.instead.set('/media', () => says({ type: 'wrong_type', title: 'No' }, status));
  await sync.run();
  expect(await left()).toEqual([[1, 'file_stuck']]);
});

it('sends a record again that the base has lost', async () => {
  const id = await record('Bahi', 1);
  base.instead.set('/media', () => says({ type: 'too_many_uploads', title: 'Wait' }, 429, 1));
  await sync.run();
  expect(await left()).toEqual([[1, null]]);
  base.records.clear();
  await open();
  base.instead.clear();
  await sync.run();
  expect(await left()).toEqual([[0, null]]);
  await sync.run();
  await sync.run();
  expect(await left()).toEqual([]);
  expect(base.records.get(id)).toHaveLength(1);
});

// Who may send

it.each(['banned', 'paused'])('locks the records while %s, and sends them after', async (type) => {
  const id = await record();
  base.instead.set('/me', () => says({ type, title: 'This account is banned' }, 403));
  await sync.run();
  expect(await left()).toEqual([[0, null]]);
  expect(handset.safe.has(tokenOf(SEAT))).toBe(true);
  await expect(record()).rejects.toThrow('closed');
  base.instead.clear();
  await sync.run();
  expect(await left()).toEqual([]);
  expect(base.records.has(id)).toBe(true);
});

it('lets a stopped operator finish and send, but not begin', async () => {
  const { store } = vault;
  const id = program.phone.ciphers.id();
  const about = { seat: SEAT, form: FORM, language: 'en', started_at: stamp(new Date()) };
  await store.start({ id, ...about });
  const [form] = base.me.forms as Fields[];
  base.me = { ...base.me, state: 'stopped', forms: [{ ...form, open: false }] };
  await sync.run();
  await expect(store.start({ id: 'another', ...about })).rejects.toThrow('closed');
  const { ciphers, version } = program.phone;
  await store.finish(id, { consent: false, answers: {} }, new Date(), version, ciphers);
  await sync.run();
  expect([await left(), base.records.has(id)]).toEqual([[], true]);
});

it('keeps the records when the 14 days are over', async () => {
  await record();
  base.instead.set('/records', () => says({ type: 'too_late', title: 'Too late' }, 403));
  await sync.run();
  expect(await left()).toEqual([[0, null]]);
  expect((await vault.store.seats())[0]?.trouble?.type).toBe('too_late');
});

it('keeps the records when its token has ended, and sends them after joining again', async () => {
  const id = await record();
  base.tokens.clear();
  await sync.run();
  expect((await vault.store.seats())[0]?.trouble?.type).toBe('signed_out');
  await join(program.phone, vault.store, 'ABCDE23456');
  await sync.run();
  expect([await left(), base.records.has(id)]).toEqual([[], true]);
});

it('sends records while the base is closed, and leaves forms for later', async () => {
  await record();
  const [form] = base.me.forms as Fields[];
  base.me = { ...base.me, maintenance: 'Back at 14:00', forms: [{ ...form, checksum: 'two' }] };
  await sync.run();
  expect(await left()).toEqual([]);
  expect(base.asked).not.toContain(`GET /forms/${FORM}`);
  expect((await vault.store.seats())[0]?.maintenance).toBe('Back at 14:00');
});

it('rests as long as the server asks, for records and for files apart', async () => {
  vi.useFakeTimers({ toFake: ['performance'] });
  await record('Bahi', 1);
  const tooMany = () => says({ type: 'too_many_uploads', title: 'Too many files today' }, 429, 120);
  base.instead.set('/media', tooMany);
  expect((await sync.run()).wait).toBe(120);
  base.asked.length = 0;
  await record('Kondoa');
  vi.advanceTimersByTime(119_000);
  expect((await sync.run()).wait).toBe(1);
  expect(base.asked).toContain('POST /records');
  expect(base.asked).not.toContain('POST /media');
  base.instead.clear();
  vi.advanceTimersByTime(1_000);
  await sync.run();
  await sync.run();
  expect(await left()).toEqual([]);
});

it('says how wrong the clock is', async () => {
  await open(() => new Date(Date.now() - 3 * 3_600_000));
  expect((await sync.run()).clock).toBe(-180);
});

// Amounts

it('stays inside the limits of a request', async () => {
  for (let n = 0; n < 7; n++) await record(`${n}${'"'.repeat(150_000)}`);
  for (let n = 0; n < 60; n++) await record(`small ${n}`);
  const sizes: number[] = [];
  const ask = base.ask.bind(base);
  base.ask = (method, path, token, body) => {
    if (path === '/records') {
      expect(JSON.parse(body ?? '').records.length).toBeLessThanOrEqual(LIMITS.records);
      sizes.push(Buffer.byteLength(body ?? ''));
    }
    return ask(method, path, token, body);
  };
  await sync.run();
  expect(Math.max(...sizes)).toBeLessThanOrEqual(LIMITS.batch_bytes);
  expect(base.records.size).toBe(67);
  expect(await left()).toEqual([]);
}, 60_000);

it('sends less at once when the server finds it too much', async () => {
  const ids = [await record('a'), await record('b'), await record('c')];
  base.instead.set('/records', ({ records }) =>
    (records as Fields[]).some((one) => one.id === ids[1])
      ? says({ type: 'too_large', title: 'Too large' }, 413)
      : undefined,
  );
  await sync.run();
  expect(await vault.store.records()).toMatchObject([{ id: ids[1], reason: 'too_large' }]);
  expect([...base.records.keys()].sort()).toEqual([ids[0], ids[2]].sort());
});

it('runs only once at a time', async () => {
  await record();
  await Promise.all([sync.run(), sync.run(), sync.run()]);
  expect(base.asked.filter((one) => one === 'POST /records')).toHaveLength(1);
});

// Several studies

it('holds two studies, and trouble in one does not stop the other', async () => {
  await join(program.phone, vault.store, 'fghjk 23456');
  await sync.run();
  await record('Bahi', 0, 'operator-1');
  const other = await record('Kondoa', 0, 'operator-2');
  handset.safe.delete(tokenOf('operator-1'));
  await sync.run();
  expect(await vault.store.records()).toMatchObject([{ seat: 'operator-1' }]);
  expect(base.records.has(other)).toBe(true);
  expect((await vault.store.seats()).map((one) => [one.study, one.trouble?.type])).toEqual([
    ['Water in Bahi', 'signed_out'],
    ['Wells in Kondoa', undefined],
  ]);
});

it('remembers a code whose answer was lost, and forgets one that is wrong or done', async () => {
  base.lost = { at: 1, after: true };
  await expect(join(program.phone, vault.store, 'FGHJK-23456')).rejects.toThrow();
  base.lost = undefined;
  await expect(join(program.phone, vault.store, 'WRONG-CODE')).rejects.toThrow('code_not_valid');
  await open();
  expect(await unfinished(program.phone)).toBe('FGHJK23456');
  await join(program.phone, vault.store, 'FGHJK23456');
  expect([base.tokens.size, await unfinished(program.phone)]).toEqual([2, undefined]);
});

// What must hold when only a part of the work goes wrong

const inside = () => (vault.store as unknown as { db: Database }).db;
const seatNow = async (n = 0) => (await vault.store.seats())[n];

it('shows a record whose photo this phone no longer has, and keeps it', async () => {
  const id = await record('Bahi', 2);
  const [gone] = await inside().all<{ sha256: string }>('SELECT sha256 FROM files');
  await inside().run('DELETE FROM files WHERE sha256 = ?', gone?.sha256 ?? '');
  await sync.run();
  expect(await left()).toEqual([[1, 'file_gone']]);
  expect(base.stored.size, 'The other photo went on').toBe(1);
  expect(handset.files().sealed).toHaveLength(2);
  await sync.run();
  expect(await left()).toEqual([[1, 'file_gone']]);
  expect(base.records.get(id)).toHaveLength(1);
});

it('does not finish a record that names a photo which is not here', async () => {
  const { store } = vault;
  const { ciphers, version } = program.phone;
  const id = ciphers.id();
  await store.start({ id, seat: SEAT, form: FORM, language: 'en', started_at: stamp(new Date()) });
  const picture = 'a'.repeat(64);
  const answers = { village: 'Bahi', picture };
  await expect(
    store.finish(id, { consent: true, answers }, new Date(), version, ciphers),
  ).rejects.toMatchObject({ question: 'picture', sha256: picture });
  expect([await left(), (await store.drafts()).length]).toEqual([[], 1]);
});

it.each(['banned', 'paused', 'signed_out'])(
  'stays locked after %s until the base says yes',
  async (type) => {
    const { store } = vault;
    const draft = program.phone.ciphers.id();
    const about = { seat: SEAT, form: FORM, language: 'en', started_at: stamp(new Date()) };
    await store.start({ id: draft, ...about });
    base.instead.set('/me', () => says({ type, title: 'No' }, type === 'signed_out' ? 401 : 403));
    await sync.run();
    base.instead.set('/me', () => says({ type: 'our_fault', title: 'We hit a problem' }, 502));
    await sync.run();
    expect((await seatNow())?.trouble?.type).toBe('our_fault');
    await expect(store.start({ id: 'new', ...about })).rejects.toThrow('closed');
    const { ciphers, version } = program.phone;
    await store.finish(draft, { consent: false, answers: {} }, new Date(), version, ciphers);
    expect(await left(), 'A draft can still be finished').toEqual([[0, null]]);
    base.instead.clear();
    await sync.run();
    expect(await seatNow()).toMatchObject({ locked: null, trouble: null });
    await store.start({ id: 'new', ...about });
  },
);

it('opens a locked seat when the operator joins again', async () => {
  base.tokens.clear();
  await sync.run();
  expect((await seatNow())?.locked).toBe('signed_out');
  await join(program.phone, vault.store, 'ABCDE23456');
  expect(await seatNow()).toMatchObject({ locked: null, trouble: null });
});

it('does not call a sync good in which a part had to rest', async () => {
  let clock = Date.now();
  await open(() => new Date(clock));
  await record('Bahi', 1);
  base.instead.set('/media', () => says({ type: 'too_many_uploads', title: 'Wait' }, 429, 120));
  await sync.run();
  const before = await seatNow();
  expect(before?.trouble?.type).toBe('too_many_uploads');
  clock += 60_000;
  await sync.run();
  expect(await seatNow()).toEqual(before);
});

it('goes past a photo that never gets through, and says that not everything was sent', async () => {
  let clock = Date.now();
  await open(() => new Date(clock));
  await record('Bahi', 4);
  const before = await seatNow();
  const put = base.put.bind(base);
  let bad = '';
  base.put = (url, bytes) => {
    bad ||= url;
    return url === bad ? Promise.reject(new Error('Too slow')) : put(url, bytes);
  };
  clock += 60_000;
  expect(await sync.run()).toMatchObject({ offline: true });
  expect(base.stored.size).toBe(3);
  expect(base.asked).toContain('POST /records/standing');
  expect(await seatNow()).toEqual(before);
  base.put = put;
  expect(await sync.run()).toMatchObject({ offline: false });
  await sync.run();
  expect(await left()).toEqual([]);
});

it.each(['no answer', 'a fault'])(
  'stops the files after three failures (%s), and does the rest',
  async (how) => {
    await join(program.phone, vault.store, 'FGHJK23456');
    await sync.run();
    await record('Bahi', 5);
    const other = await record('Kondoa', 0, 'operator-2');
    let puts = 0;
    base.put = async () => {
      puts += 1;
      if (how === 'a fault') return 503;
      throw new Error('Too slow');
    };
    expect(await sync.run()).toMatchObject({ offline: true });
    expect(puts).toBe(3);
    expect(base.records.has(other)).toBe(true);
    expect(await vault.store.records()).toMatchObject([{ seat: 'operator-1', reason: null }]);
  },
);
