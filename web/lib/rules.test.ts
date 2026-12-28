import { expect, test } from 'vitest';
import { changes, GROUPS, linkOf, noPageRules, type Rule, schoolChanges, showValue } from './rules';
import { words } from './words';

const rule = (key: string, value: unknown, more: Partial<Rule> = {}): Rule => ({
  ...{ key, value, category: 'format', source: 'common', replaces: null },
  ...more,
});

test.each([
  ['margin_left_cm', 4, '4.0 cm'],
  ['margin_left_cm', 2.54, '2.54 cm'],
  ['font_size_pt', 12, '12 points'],
  ['line_spacing', 1.5, '1.5'],
  ['most_words', 30000, '30,000 words'],
  ['similarity_limit_percent', 20, '20%'],
  ['justify', false, 'No'],
  ['language', 'sw', 'Kiswahili'],
  ['mark_sheet', [{ part: 'a', marks: 100 }], '1 part'],
  ['least_pages', undefined, 'No rule'],
])('%s of %j reads "%s"', (key, value, text) => {
  expect(showValue(key, value)).toBe(text);
});

test('every rule on screen has a name, and is there once', () => {
  const keys = Object.values(GROUPS).flat();
  expect(new Set(keys).size).toBe(keys.length);
  expect(Object.keys(words.rules.names).sort()).toEqual([...keys].sort());
});

test('what a school changed, also under an own rule, but not where both agree', () => {
  const school = (key: string, value: unknown, from?: unknown) =>
    rule(key, value, { source: 'school', replaces: from === undefined ? null : rule(key, from) });
  const own = rule('font_size_pt', 11, { source: 'own', replaces: school('font_size_pt', 13, 12) });
  const rules = [
    school('margin_left_cm', 3, 4),
    school('margin_right_cm', 2.5, 2.5),
    school('most_words', 30000),
    rule('justify', true),
    own,
  ];
  expect(schoolChanges(rules)).toEqual([
    { key: 'margin_left_cm', from: 4, to: 3 },
    { key: 'most_words', from: undefined, to: 30000 },
    { key: 'font_size_pt', from: 12, to: 13 },
  ]);
  expect(noPageRules(rules)).toBe(false);
  expect(noPageRules([own])).toBe(false);
  expect(noPageRules([rule('justify', true)])).toBe(true);
});

test('changes between two sets of rules', () => {
  const before = [rule('a', 1), rule('b', [1]), rule('c', 3)];
  const after = [rule('a', 2), rule('b', [1]), rule('d', 4)];
  expect(changes(before, after)).toEqual([
    { key: 'a', from: 1, to: 2 },
    { key: 'c', from: 3, to: undefined },
    { key: 'd', from: undefined, to: 4 },
  ]);
});

test('only a web address becomes a link', () => {
  expect(linkOf(rule('a', 1, { source_url: 'https://a.example/b.pdf' }))).toBe(
    'https://a.example/b.pdf',
  );
  expect(linkOf(rule('a', 1, { source_url: 'javascript:alert(1)' }))).toBeUndefined();
  expect(linkOf(rule('a', 1))).toBeUndefined();
});
