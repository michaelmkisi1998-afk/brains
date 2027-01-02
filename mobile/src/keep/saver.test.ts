import { expect, it } from 'vitest';
import type { Filled } from './record';
import { Saver } from './saver';

const typed = (village: string): Filled => ({ consent: true, answers: { village } });

it('saves the newest answers last, skips what is old, and waits for a file', async () => {
  const saved: string[] = [];
  const save = async (filled: Filled, file?: unknown) => {
    await new Promise((go) => setTimeout(go, 1));
    saved.push(`${filled.answers.village}${file ? ' and a photo' : ''}`);
  };
  const saver = new Saver(save, () => undefined);
  for (const village of ['B', 'Ba', 'Bah', 'Bahi']) saver.put(typed(village));
  const file = { name: 'n', question: 'q', sha256: 's', type: 'jpeg', bytes: 1 } as const;
  await saver.withFile(typed('Bahi'), file);
  saver.put(typed('Bahi 2'));
  await saver.idle();
  expect(saved).toEqual(['B', 'Bahi', 'Bahi and a photo', 'Bahi 2']);
});

it('says when an answer could not be saved, and goes on', async () => {
  const told: boolean[] = [];
  let full = true;
  const save = async () => {
    if (full) throw new Error('The phone is full');
  };
  const saver = new Saver(save, (saved) => told.push(saved));
  saver.put(typed('a'));
  await saver.idle();
  full = false;
  saver.put(typed('ab'));
  await saver.idle();
  expect(told).toEqual([false, true]);
});
