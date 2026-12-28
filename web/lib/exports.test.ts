import { expect, test } from 'vitest';
import { type Check, say } from './exports';
import type { Rule } from './rules';

const check = (rule: string, wanted: unknown, found: unknown, pages: number[] = [], ok = false) =>
  ({ rule, wanted, found, pages, ok }) as Check;
const line = (one: Check, rules: Rule[] = []) => {
  const { name, says, pages } = say(one, rules, 'UDSM');
  return `${name}: ${says}. ${pages}`.trim();
};
const rule = (key: string, value: unknown, source: Rule['source']): Rule => ({
  ...{ key, value, source, category: 'format' },
});

test('a rule that passes names who asks for it, but only if the rule is still the same', () => {
  const passed = check('margin_left_cm', 4, 4, [], true);
  expect(line(passed, [rule('margin_left_cm', 4, 'school')])).toBe(
    'Left margin: 4.0 cm, as UDSM asks.',
  );
  expect(line(passed, [rule('margin_left_cm', 4, 'own')])).toBe(
    'Left margin: 4.0 cm, as you chose.',
  );
  expect(line(passed, [rule('margin_left_cm', 3, 'school')])).toBe('Left margin: 4.0 cm.');
  expect(
    line(check('paper', [21, 29.7], [21, 29.7], [], true), [rule('paper_width_cm', 21, 'common')]),
  ).toBe('Paper size: 21.0 cm × 29.7 cm, as the common rules ask.');
  expect(line(check('page_numbers', ['9'], ['9'], [], true))).toBe(
    'Page numbers: right on every page.',
  );
});

test.each([
  [
    check('margin_right_cm', 2.5, 1.27, [3]),
    'Right margin: should be 2.5 cm, but we found 1.27 cm. On page 3 of the PDF.',
  ],
  [
    check('margin_bottom_cm', 2.5, false, [3, 4, 9]),
    'Bottom margin: should be 2.5 cm, but something runs into it. On pages 3, 4 and 9 of the PDF.',
  ],
  [
    check('font', 'Arial', ['☃'], [1, 2, 3, 4, 5, 6, 7, 8, 9, 10]),
    'Font: Arial does not have “☃” (U+2603), so the page shows an empty box or another font. On pages 1, 2, 3, 4, 5, 6, 7, 8, 9 and 10 and perhaps more of the PDF.',
  ],
  [
    check('font', 'Arial', ['NotoSans-Regular', '😀'], [2]),
    'Font: Arial does not have “😀” (U+1F600), so the page shows an empty box or another font; should be Arial, but we also found NotoSans-Regular. On page 2 of the PDF.',
  ],
  [
    check('paper', [21, 29.7], [21.59, 27.94], [1]),
    'Paper size: should be 21.0 cm × 29.7 cm, but we found 21.59 cm × 27.94 cm. On page 1 of the PDF.',
  ],
  [check('page_numbers', ['9'], ['']), 'Page numbers: missing or wrong.'],
  [
    check('font_size_pt', 12, [11, 14.5], [2]),
    'Letter size: should be 12 points, but we found 11 points and 14.5 points. On page 2 of the PDF.',
  ],
  [check('most_pages', 1, 23), 'Most pages: at most 1 page, but we counted 23 pages.'],
  [check('least_pages', 15, 9), 'Fewest pages: at least 15 pages, but we counted 9 pages.'],
  [check('justify', true, false), 'Straight right edge: the lines do not end at the same place.'],
  [check('from_the_future', 'a', 'b'), 'from_the_future: should be a, but we found b.'],
])('a broken rule: %#', (one, text) => {
  expect(line(one)).toBe(text);
  expect(say(one, []).fix).not.toBe('');
});
