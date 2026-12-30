import { expect, test } from 'vitest';
import type { Run } from './blocks';
import { blocksIn, retype, rewrite, type SolutionLine, stateOf } from './solutions';

const run = (text: string, bold = false) => ({ text, bold }) as Run;

test('new words take the look of the words before them, and the rest keeps its own', () => {
  const runs = [run('We chose '), run('150', true), run(' households.')];
  expect(retype(runs, 'We chose 150 households.')).toBe(runs);
  expect(retype(runs, 'We chose 1500 households.')).toEqual([
    run('We chose '),
    run('1500', true),
    run(' households.'),
  ]);
  expect(retype(runs, 'Now we chose 150 households.')).toEqual([
    run('Now we chose '),
    run('150', true),
    run(' households.'),
  ]);
  expect(retype([run('We chose 150.')], 'We chose 1500 homes.')).toEqual([
    run('We chose 1500 homes.'),
  ]);
  expect(retype([run('old', true)], 'new')).toEqual([run('new', true)]);
});

test('only the edited paragraphs of a section change, and an emptied one goes', () => {
  const table = { kind: 'table', rows: [] };
  const content = {
    heading: 'Methods',
    level: 1,
    blocks: [
      { kind: 'paragraph', page: 4, layout: 'normal', runs: [run('One')] },
      table,
      { kind: 'paragraph', runs: [run('Two')] },
    ],
  };
  expect(rewrite(content, { 0: 'One more', 2: ' ' })).toEqual({
    heading: 'Methods',
    level: 1,
    blocks: [{ kind: 'paragraph', page: 4, layout: 'normal', runs: [run('One more')] }, table],
  });
});

test('a part keeps its details, and a reply is only a reply', () => {
  const part = { content: 'To count', details: { scope: 'general' } };
  expect(rewrite(part, { 0: 'To measure' })).toEqual({ ...part, content: 'To measure' });
  expect(rewrite({ reply: 'Yes' }, { 0: 'No' })).toEqual({ reply: 'No' });
  expect(blocksIn({ reply: 'One\n\nTwo' })).toHaveLength(2);
  expect(blocksIn(null)).toEqual([]);
});

test('an approval that was undone says so', () => {
  const line = { status: 'applied', kind: 'text_fix', can_undo: true } as SolutionLine;
  expect(stateOf(line)).toBe('applied');
  expect(stateOf({ ...line, can_undo: false })).toBe('undone');
  expect(stateOf({ ...line, can_undo: false, kind: 'undo' })).toBe('applied');
});

test('a citation stays whole or becomes words, and nothing typed beside it is part of it', () => {
  const cite = { id: 'c1', sources: [{ reference_id: 'r', locator: '' }], narrative: false };
  const cited = { ...run('(Komba, 2020)'), cite };
  const words = (text: string) => ({ ...run(text), cite: null });
  expect(retype([run('Dry '), cited], 'Very dry (Komba, 2020)')).toEqual([run('Very dry '), cited]);
  expect(retype([run('Dry '), cited], 'Dry (Komba, 2020) here')).toEqual([
    run('Dry '),
    cited,
    words(' here'),
  ]);
  expect(retype([cited, run('.')], 'So (Komba, 2020).')).toEqual([words('So '), cited, run('.')]);
  expect(retype([run('Dry '), cited, run('.')], 'Dry (Komba, 2021).')).toEqual([
    run('Dry '),
    words('(Komba, 2021)'),
    run('.'),
  ]);
  expect(retype([cited], 'new')).toEqual([words('new')]);
});
