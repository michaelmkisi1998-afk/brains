import { Editor } from '@tiptap/core';
import { afterEach, expect, test } from 'vitest';
import type { Block, Paragraph } from '@/lib/blocks';
import { toBlocks, toDoc } from './convert';
import { nextMarker, toggleList } from './lists';
import { extensions } from './schema';

let editor: Editor;
afterEach(() => editor.destroy());
const open = (...items: [string | null, string][]) => {
  const blocks = items.map(([marker, text]) => ({
    kind: 'paragraph',
    marker,
    layout: marker ? 'hanging' : 'normal',
    runs: [{ text }],
  }));
  editor = new Editor({ extensions: extensions('p'), content: toDoc(blocks as Block[]) });
};
const now = () =>
  (toBlocks(editor.getJSON()) as Paragraph[]).map((p) => [
    p.marker ?? null,
    p.runs.map((r) => r.text).join(''),
  ]);
const press = (key: string) =>
  editor.view.someProp('handleKeyDown', (f) =>
    f(editor.view, new KeyboardEvent('keydown', { key })),
  );

test.each([
  ['\u2022', '\u2022'],
  ['9.', '10.'],
  ['3.2', '3.3'],
  ['(b)', '(c)'],
  ['(iv)', null],
  ['i.', null],
  [null, null],
])('after %s comes %s', (marker, next) => {
  editor = new Editor({ extensions: extensions('p') });
  expect(nextMarker(marker)).toBe(next);
});

test('Enter makes the next item, and moves on those below it', () => {
  open(['1.', 'one'], ['2.', 'two'], ['3.', 'three'], [null, 'text'], ['3.', 'other']);
  editor.commands.setTextSelection(4);
  press('Enter');
  expect(now()).toEqual([
    ['1.', 'one'],
    ['2.', ''],
    ['3.', 'two'],
    ['4.', 'three'],
    [null, 'text'],
    ['3.', 'other'],
  ]);
  press('Enter');
  expect(now()[1]).toEqual([null, '']);
});

test('Backspace at the start takes away the marker, not the words', () => {
  open([null, 'a'], ['\u2022', 'b']);
  editor.commands.setTextSelection(4);
  press('Backspace');
  expect(now()).toEqual([
    [null, 'a'],
    [null, 'b'],
  ]);
});

test('the list buttons turn a list on and off', () => {
  open([null, 'a'], [null, 'b']);
  editor.commands.selectAll();
  toggleList(editor, 'numbers');
  expect(now()).toEqual([
    ['1.', 'a'],
    ['2.', 'b'],
  ]);
  toggleList(editor, 'bullets');
  toggleList(editor, 'bullets');
  expect(now()).toEqual([
    [null, 'a'],
    [null, 'b'],
  ]);
});
