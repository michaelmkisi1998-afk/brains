import { expect, test } from 'vitest';
import type { Block, Paragraph, Run } from './blocks';
import { compare, folds, type MarkedRun, markRuns, type Side, same } from './word-diff';

const p = (...texts: (string | Partial<Run>)[]) =>
  ({
    kind: 'paragraph',
    runs: texts.map((one) => (typeof one === 'string' ? { text: one } : one)),
  }) as Paragraph;
const runs = (side: Side, at: number) => (side.blocks[at] as Paragraph).runs as MarkedRun[];
const marked = (side: Side, at: number) => runs(side, at).filter((run) => run.mark);

test('the longest row that both lists share', () => {
  expect(same(['a', 'b', 'c', 'd'], ['a', 'x', 'c', 'd'])).toEqual([
    [0, 0],
    [2, 2],
    [3, 3],
  ]);
  expect(same([], ['a'])).toEqual([]);
  expect(same(['a', 'a'], ['a'])).toEqual([[0, 0]]);
});

test('added words are marked after, and nothing before', () => {
  const { before, after } = compare(
    [p('Water is scarce.')],
    [p('Water is scarce. Nobody counted the wells.')],
  );
  expect(marked(before, 0)).toEqual([]);
  expect(marked(after, 0)).toEqual([{ text: 'Nobody counted the wells.', mark: 'new' }]);
  expect(after.changed).toEqual([true]);
  expect(before.whole.size).toBe(0);
});

test('one changed word is marked on both sides, with its bold kept', () => {
  const { before, after } = compare(
    [p('We chose ', { text: 'many households', bold: true }, ' by hand.')],
    [p('We chose ', { text: '150 households', bold: true }, ' by hand.')],
  );
  expect(marked(before, 0)).toEqual([{ text: 'many', bold: true, mark: 'gone' }]);
  expect(marked(after, 0)).toEqual([{ text: '150', bold: true, mark: 'new' }]);
  expect(
    runs(after, 0)
      .map((run) => run.text)
      .join(''),
  ).toBe('We chose 150 households by hand.');
});

test('a new paragraph is new as a whole, and the others are not touched', () => {
  const old = [p('One two three.'), p('Four five six.')];
  const { before, after } = compare(old, [
    old[0] as Block,
    p('Quite another thing.'),
    old[1] as Block,
  ]);
  expect(before.changed).toEqual([false, false]);
  expect(before.near).toEqual([true, true]);
  expect(after.changed).toEqual([false, true, false]);
  expect(marked(after, 1).map((run) => run.text)).toEqual(['Quite another thing.']);
});

test('a paragraph that was taken out is marked before', () => {
  const { before, after } = compare(
    [p('Keep this one.'), p('Drop that line now.')],
    [p('Keep this one.')],
  );
  expect(marked(before, 1)[0]).toMatchObject({ text: 'Drop that line now.', mark: 'gone' });
  expect(after.changed).toEqual([false]);
});

test('what cannot be marked word by word is different as a whole', () => {
  const table = (text: string) =>
    ({ kind: 'table', columns: 1, header_rows: 1, rows: [[{ text }]] }) as unknown as Block;
  const tables = compare([table('5')], [table('6')]);
  expect(tables.after.whole.has(tables.after.blocks[0] as Block)).toBe(true);
  const look = compare([p('Same words')], [p({ text: 'Same words', bold: true })]);
  expect(look.after.whole.size).toBe(1);
  expect(marked(look.after, 0)).toEqual([]);
});

test('runs are cut where a mark begins and ends', () => {
  const cut = markRuns([{ text: 'abcdef' } as Run], [[2, 4]], 'new');
  expect(cut).toEqual([{ text: 'ab' }, { text: 'cd', mark: 'new' }, { text: 'ef' }]);
});

test('only a long stretch without a change is folded away', () => {
  expect(folds([false, false, true, false, false, false])).toEqual([
    { from: 0, to: 3, hidden: false },
    { from: 3, to: 6, hidden: true },
  ]);
  expect(folds([])).toEqual([]);
});
