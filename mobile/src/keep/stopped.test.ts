/**
 * Stops the app at every single step of one working day, and cuts the network at every request.
 * Afterwards nothing may be lost, and nothing may be there twice.
 */
import { createHash } from 'node:crypto';
import { afterEach, beforeAll, describe, expect, it } from 'vitest';
import { Base } from './base-for-tests';
import { again, day, face, type Memory, shaOf, takePhotos } from './day-for-tests';
import { Handset, Program, type Stop } from './phone-for-tests';
import { Vault } from './vault';

beforeAll(takePhotos);

const handsets: Handset[] = [];
afterEach(() => {
  for (const one of handsets.splice(0)) one.throwAway();
});

async function nothingLostOrDoubled(base: Base, handset: Handset, memory: Memory) {
  const last = new Program(handset, base);
  const { store } = await Vault.open(last.phone);
  const [form] = await store.forms();
  expect([await store.records(), await store.drafts()]).toEqual([[], []]);
  expect([form?.done, form?.cleared]).toEqual([1, 2]);
  last.close();
  expect(handset.files()).toEqual({ sealed: [], plain: [] });

  expect(base.tokens.size, 'One phone, and not two').toBe(1);
  expect([...base.records.keys()].sort()).toEqual([memory.yes.id, memory.no.id].sort());
  const [yes, ...more] = base.records.get(memory.yes.id as string) ?? [];
  const [no, ...other] = base.records.get(memory.no.id as string) ?? [];
  expect([...more, ...other], 'No second copy').toEqual([]);
  expect(JSON.parse(yes?.text ?? '')).toMatchObject({
    consent: true,
    answers: {
      ...{ village: 'Bahi', picture: shaOf(again) },
      people: [{ called: 'Neema' }, { called: 'Asha', face: shaOf(face) }],
    },
  });
  expect(JSON.parse(no?.text ?? '')).toMatchObject({ consent: false, answers: {} });
  const photos = [...base.stored.values()].map((bytes) =>
    createHash('sha256').update(bytes).digest('hex'),
  );
  expect(photos.sort()).toEqual([shaOf(again), shaOf(face)].sort());
}

/** Works until a day goes by without a stop. Returns how many steps the last day had. */
async function live(stops: Stop[], base = new Base(), days = 1): Promise<number> {
  const handset = new Handset();
  handsets.push(handset);
  const memory: Memory = { yes: {}, no: {} };
  let steps = 0;
  for (const stop of [...stops, ...Array(days).fill(undefined)]) {
    const program = new Program(handset, base, stop);
    await program.run(day(program, memory, 'abcde-23456'));
    steps = program.steps;
    program.close();
  }
  await nothingLostOrDoubled(base, handset, memory);
  return steps;
}

describe('one working day', () => {
  it('ends with everything at base', async () => {
    expect(await live([])).toBeGreaterThan(100);
  });

  // Just after one step is the same as just before the next one.
  it('can be stopped at every step', async () => {
    const steps = await live([]);
    for (let at = 1; at <= steps; at++)
      await live([{ at, after: false }]).catch((error) => {
        throw new Error(`Stopped at step ${at} of ${steps}: ${error.stack}`);
      });
  }, 600_000);

  it('can be stopped again and again', async () => {
    let seed = 7;
    const next = (most: number) => {
      seed = (seed * 48271) % 2147483647;
      return 1 + (seed % most);
    };
    for (let n = 0; n < 30; n++) {
      const stops = Array.from({ length: 6 }, () => ({ at: next(90), after: next(2) === 1 }));
      await live(stops).catch((error) => {
        throw new Error(`${JSON.stringify(stops)}: ${error.stack}`);
      });
    }
  }, 600_000);

  it.each([false, true])(
    'can lose the network at every request (after it: %s)',
    async (after) => {
      const usual = new Base();
      await live([], usual);
      for (let at = 1; at <= usual.asked.length; at++) {
        const base = new Base();
        base.lost = { at, after };
        await live([], base, 2).catch((error) => {
          throw new Error(`Lost at ${usual.asked[at - 1]}, request ${at}: ${error.stack}`);
        });
      }
    },
    600_000,
  );
});
