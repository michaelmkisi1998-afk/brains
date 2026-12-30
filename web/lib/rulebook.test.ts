import { expect, test } from 'vitest';
import { faultIn, titleOf, type Written, withRule } from './rulebook';
import { readValue } from './rules';

const rule = (key: string, value: unknown, applies_to: Written['applies_to'] = 'all'): Written => ({
  ...{ key, value, applies_to, checked_on: '2026-12-30' },
});

test('a fault names the rule as people know it', () => {
  expect(titleOf(rule('margin_left_cm', 4, 'masters'))).toBe('Left margin · Master’s');
  expect(faultIn('margin_left_cm (all): add the link.')).toBe(
    'Left margin · All work: add the link.',
  );
  expect(faultIn('Nothing is different from the rules in use.')).toMatch(/^Nothing/);
});

test('an edited rule stays in its place, also when it holds for other work', () => {
  const [a, b] = [rule('font', 'Arial'), rule('justify', true)];
  const next = rule('font', 'Arial', 'phd');
  expect(withRule([a, b], next, a)).toEqual([next, b]);
  expect(withRule([a, b], next)).toEqual([a, b, next]);
});

test('a value is read by the kind of its rule', () => {
  expect(readValue('margin_left_cm', '2,5', [])).toBe(2.5);
  expect(readValue('margin_left_cm', 'wide', [])).toBeUndefined();
  expect(readValue('justify', 'false', [])).toBe(false);
  expect(readValue('citation_style', '', [])).toBeUndefined();
  expect(readValue('mark_sheet', '', [{ part: ' Intro ', marks: 100 }])).toEqual([
    { part: 'Intro', marks: 100 },
  ]);
  expect(readValue('mark_sheet', '', [{ part: '', marks: 100 }])).toBeUndefined();
});
