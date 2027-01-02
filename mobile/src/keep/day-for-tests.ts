/**
 * One working day of an operator, as a person would do it: join, fetch the form, one interview with
 * photos, one refusal, and sync. It goes on from wherever the phone is.
 */
import { createHash } from 'node:crypto';
import { writeFileSync } from 'node:fs';
import { join as path } from 'node:path';
import sharp from 'sharp';
import { expect } from 'vitest';
import type { Json } from '../../../web/lib/form-rules';
import type { Filled } from '../../../web/lib/respond';
import { clean } from './clean';
import { join } from './join';
import type { Program } from './phone-for-tests';
import { stamp } from './record';
import { Sync } from './sync';
import { Vault } from './vault';

const MOST = 50 * 1024 * 1024;
export let [house, again, face]: Uint8Array[] = [];
export const takePhotos = async () => {
  const picture = async (shade: number) =>
    new Uint8Array(
      await sharp({
        create: { width: 8, height: 8, channels: 3, background: { r: shade, g: 9, b: 9 } },
      })
        .withExif({ IFD0: { Model: 'Handset 9000' } })
        .jpeg()
        .toBuffer(),
    );
  [house, again, face] = [await picture(10), await picture(99), await picture(200)];
};
export const shaOf = (bytes?: Uint8Array) =>
  createHash('sha256')
    .update(clean(bytes as Uint8Array).bytes)
    .digest('hex');

/** What the operator remembers, so that the phone can be compared with it. */
export type Memory = {
  [who in 'yes' | 'no']: { id?: string; saved?: Filled; finishing?: true; done?: true };
};

/** One day of work. It goes on from wherever the phone is, as a person would. */
export async function day(
  { phone, handset }: Program,
  memory: Memory,
  code: string,
): Promise<void> {
  const vault = await Vault.open(phone);
  const { store } = vault;
  expect(handset.files().plain, 'Plain copies are cleared at the start').toEqual([]);
  if (!(await store.seats()).length) await join(phone, store, code).catch(ifOffline);
  const sync = new Sync(phone, vault);
  await sync.run();
  const [form] = await store.forms();
  if (!form?.ready) return; // No network yet, so no form yet.

  const begin = async (who: 'yes' | 'no') => {
    const mine = memory[who];
    const draft = mine.id ? await store.draft(mine.id) : undefined;
    if (draft) {
      if (mine.saved) expect(draft.filled, 'A saved answer is still there').toEqual(mine.saved);
      return draft.filled;
    }
    expect(mine.saved && !mine.finishing, 'A draft is never gone').toBeFalsy();
    if (mine.finishing) return undefined; // It was finished just before the app stopped.
    mine.id = phone.ciphers.id();
    const about = { id: mine.id, seat: form.seat, form: form.id, language: 'en' };
    await store.start({ ...about, started_at: stamp(phone.now()) });
    return { consent: null, answers: {} } as Filled;
  };
  const save = async (who: 'yes' | 'no', next: Filled, question = '', photo?: Uint8Array) => {
    const mine = memory[who];
    const id = mine.id as string;
    let file: Awaited<ReturnType<typeof vault.seal>> | undefined;
    const plain = path(handset.plain, 'photo.jpg');
    if (photo) {
      writeFileSync(plain, photo);
      file = await vault.seal(question, photo, MOST);
    }
    mine.saved = undefined; // While it is being saved, either is right.
    const gone = await store.saveDraft(id, next, 'en', file);
    mine.saved = next;
    await vault.remove(gone);
  };
  const finish = async (who: 'yes' | 'no', filled: Filled) => {
    const mine = memory[who];
    mine.finishing = true;
    const id = mine.id as string;
    await vault.remove(await store.finish(id, filled, phone.now(), phone.version, phone.ciphers));
    mine.done = true;
  };

  if (!memory.yes.done) {
    if (await begin('yes')) {
      let filled: Filled = { consent: true, answers: {} };
      await save('yes', filled);
      filled = { ...filled, answers: { village: 'Bahi', picture: shaOf(house) } };
      await save('yes', filled, 'picture', house);
      filled = { ...filled, answers: { village: 'Bahi', picture: shaOf(again) } };
      await save('yes', filled, 'picture', again);
      const people: Json[] = [{ called: 'Neema' }, { called: 'Asha', face: shaOf(face) }];
      filled = { ...filled, answers: { ...filled.answers, people } };
      await save('yes', filled, 'face', face);
      await finish('yes', filled);
    }
    memory.yes.done = true;
  }
  if (!memory.no.done) {
    if (await begin('no')) await finish('no', { consent: false, answers: {} });
    memory.no.done = true;
  }
  await sync.run();
  await sync.run();
}
const ifOffline = (error: Error) => {
  if (error.constructor.name !== 'Offline') throw error;
};
