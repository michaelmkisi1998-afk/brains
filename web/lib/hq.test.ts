import { expect, test } from 'vitest';
import { dollarsFrom, hasDetails, showDetail, showSize } from './hq';

test('sizes are short', () => {
  expect(showSize(0)).toBe('0 bytes');
  expect(showSize(1536)).toBe('1.5 KB');
  expect(showSize(5 * 1024 ** 4 * 1024)).toBe('5120.0 TB');
});

test('an amount is read the way people type it', () => {
  expect(['50', '2.5', '2,5', '1,000', '$ 100,000', '1,000.50'].map(dollarsFrom)).toEqual([
    50, 2.5, 2.5, 1000, 100_000, 1000.5,
  ]);
  for (const typed of ['', 'many', '1.000,5']) expect(dollarsFrom(typed)).toBeNaN();
});

test('the Logbook speaks in words', () => {
  expect(showDetail('hq.switch.imports', false)).toBe('Off');
  expect(showDetail('hq.switch.new_accounts', 'invitation')).toBe('By invitation');
  expect(showDetail('hq.switch.maintenance', '')).toBe('nothing');
  expect(showDetail('hq.switch.maintenance', 'open')).toBe('open');
  expect(showDetail('hq.ai_limit.app', 0)).toBe('$0.00');
  expect(showDetail('hq.switch.ai', false)).toBe('Off');
  expect(showDetail('hq.banned', 'active')).toBe('In use');
  expect(showDetail('hq.admin_added', true)).toBe('Yes');
  const tip = { text_en: 'Rest.', text_sw: null, position: 3, is_on: false };
  expect(showDetail('hq.tip_added', tip)).toBe('Rest. · Place in the list 3 · Not shown');
  expect(showDetail('hq.new_thing', { a: 1 })).toBe('{"a":1}');
});

test('a line without values has nothing more to show', () => {
  const line = { details: { old: null, new: null } } as unknown as Parameters<typeof hasDetails>[0];
  expect(hasDetails(line)).toBe(false);
  expect(hasDetails({ ...line, details: { old: false, new: true } })).toBe(true);
});
