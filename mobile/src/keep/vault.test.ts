import { existsSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { join as path } from 'node:path';
import sharp from 'sharp';
import { afterEach, beforeEach, expect, it } from 'vitest';
import { Base } from './base-for-tests';
import { Handset, Program } from './phone-for-tests';
import { FileTooLarge, Stopped, Unreadable, Vault } from './vault';

const MOST = 1024 * 1024;
let handset: Handset;
let program: Program | undefined;
beforeEach(() => {
  handset = new Handset();
});
afterEach(() => {
  program?.close();
  handset.throwAway();
});
const open = (cipher?: string) => {
  program?.close();
  program = new Program(handset, new Base(), undefined, undefined, cipher);
  return Vault.open(program.phone);
};
const database = () => path(handset.dir, 'brains.db');
const picture = async () =>
  new Uint8Array(
    await sharp({ create: { width: 8, height: 8, channels: 3, background: 'red' } })
      .withExif({ IFD0: { Model: 'Handset 9000' } })
      .jpeg()
      .toBuffer(),
  );

it('refuses to collect in a database without encryption', async () => {
  // This is a real one: node:sqlite has no SQLCipher, and does not know the question.
  await expect(open('')).rejects.toEqual(new Stopped('no_cipher'));
  expect(readFileSync(database())).toHaveLength(0);
});

it('makes two keys once, and keeps them', async () => {
  await open();
  const keys = new Map(handset.safe);
  const made = ['key.database', 'key.files'].map((name) => keys.get(name));
  for (const key of made) expect(key).toMatch(/^[0-9a-f]{64}$/);
  expect(new Set(made).size).toBe(2);
  await open();
  expect(handset.safe).toEqual(keys);
});

it.each(['key.database', 'key.files'])('never replaces a database when %s is gone', async (key) => {
  await open();
  program?.close();
  handset.safe.delete(key);
  const [bytes, safe] = [readFileSync(database()), new Map(handset.safe)];
  await expect(open()).rejects.toEqual(new Stopped('key_gone'));
  expect(readFileSync(database())).toEqual(bytes);
  expect(handset.safe).toEqual(safe);
});

it('stops when the sealed files are there and the database is not', async () => {
  const vault = await open();
  await vault.seal('picture', await picture(), MOST);
  program?.close();
  rmSync(database());
  await expect(open()).rejects.toEqual(new Stopped('database_gone'));
  expect(handset.files().sealed).toHaveLength(1);
});

it.each([true, false])(
  'never takes a phone in use for a new one (photos on it: %s)',
  async (photos) => {
    const vault = await open();
    if (photos) await vault.seal('picture', await picture(), MOST);
    program?.close();
    const [before, safe] = [handset.files().sealed, new Map(handset.safe)];
    rmSync(database());
    await expect(open()).rejects.toEqual(new Stopped('database_gone'));
    expect(existsSync(database())).toBe(false);
    writeFileSync(database(), '');
    await expect(open()).rejects.toEqual(new Stopped('database_gone'));
    expect(readFileSync(database())).toHaveLength(0);
    expect([handset.files().sealed, handset.safe]).toEqual([before, safe]);
  },
);

it('opens after a stop at any step of the first start, and from then on keeps the mark', async () => {
  for (let at = 1; ; at++) {
    handset.throwAway();
    handset = new Handset();
    const first = new Program(handset, new Base(), { at, after: false });
    const ended = await first.run(Vault.open(first.phone));
    first.close();
    await open();
    program?.close();
    rmSync(database());
    await expect(open()).rejects.toEqual(new Stopped('database_gone'));
    if (ended !== 'stopped') return;
  }
});

it('stops when the database does not open, and leaves it alone', async () => {
  await open();
  program?.close();
  const damaged = Buffer.alloc(8192, 'not a database ');
  writeFileSync(database(), damaged);
  await expect(open()).rejects.toEqual(new Stopped('cannot_open'));
  expect(readFileSync(database())).toEqual(damaged);
});

it('stops when the safe of the phone does not answer or does not keep', async () => {
  program = new Program(handset, new Base());
  const { phone } = program;
  const shut = { ...phone.safe, get: () => Promise.reject(new Error('Keystore')) };
  await expect(Vault.open({ ...phone, safe: shut })).rejects.toEqual(new Stopped('safe_shut'));
  const forgets = { ...phone.safe, set: async () => undefined };
  await expect(Vault.open({ ...phone, safe: forgets })).rejects.toEqual(new Stopped('safe_shut'));
});

it('seals a photo without its notes, and opens only that very one', async () => {
  const vault = await open();
  const file = await vault.seal('picture', await picture(), MOST);
  const other = await vault.seal('picture', await picture(), MOST);
  const at = path(handset.sealed, file.name);
  const sealed = readFileSync(at);
  expect(sealed.includes('Handset 9000')).toBe(false);
  expect(sealed.includes(Buffer.from([0xff, 0xd8, 0xff]))).toBe(false);
  const plain = await vault.unseal(file);
  expect(plain).toHaveLength(file.bytes);
  expect((await sharp(plain).metadata()).exif).toBeUndefined();

  writeFileSync(at, readFileSync(path(handset.sealed, other.name)));
  await expect(vault.unseal(file)).rejects.toThrow(Unreadable);
  sealed[20] = (sealed[20] ?? 0) ^ 1;
  writeFileSync(at, sealed);
  await expect(vault.unseal(file)).rejects.toThrow(Unreadable);
  rmSync(at);
  await expect(vault.unseal(file)).rejects.toThrow(Unreadable);
});

it('refuses a file that is too large, and leaves nothing of it', async () => {
  const vault = await open();
  await expect(vault.seal('picture', await picture(), 100)).rejects.toThrow(FileTooLarge);
  expect(handset.files().sealed).toEqual([]);
});
