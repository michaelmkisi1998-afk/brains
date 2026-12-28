import { expect, test } from 'vitest';
import { sameKey } from './repeat';

test('the same answers keep their key, and other answers get a new one', () => {
  const keyFor = sameKey();
  const first = keyFor('One', 1, null);
  expect(keyFor('One', 1, null)).toBe(first);
  expect(keyFor('Two', 1, null)).not.toBe(first);
  expect(sameKey()('One', 1, null)).not.toBe(first);
});
