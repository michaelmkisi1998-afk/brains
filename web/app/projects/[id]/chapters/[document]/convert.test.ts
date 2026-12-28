import { Editor } from '@tiptap/core';
import { afterEach, expect, test } from 'vitest';
import type { Block, Cell, Paragraph, Run, Table } from '@/lib/blocks';
import { toBlocks, toDoc } from './convert';
import { extensions } from './schema';

let editor: Editor | undefined;
afterEach(() => editor?.destroy());

const open = (blocks: Block[]) => {
  editor = new Editor({ extensions: extensions('p1'), content: toDoc(blocks) });
  // Any change makes the editor repair what it thinks is wrong. It must find nothing.
  editor.view.dispatch(editor.state.tr.setMeta('look', true));
  return editor;
};
const now = () => toBlocks((editor as Editor).getJSON());

const run = (text: string, more: Partial<Run> = {}): Run => ({
  text,
  bold: false,
  italic: false,
  underline: false,
  raised: false,
  lowered: false,
  unsure: false,
  ...more,
});
const line = (text: string, more: Partial<Paragraph> = {}): Paragraph => ({
  kind: 'paragraph',
  page: null,
  sideways: false,
  runs: [run(text)],
  layout: 'normal',
  marker: null,
  ...more,
});
const cell = (text: string, more: Partial<Cell> = {}): Cell => ({
  text,
  across: 1,
  down: 1,
  unsure: false,
  ...more,
});
const table = (rows: Cell[][], columns: number, more: Partial<Table> = {}): Table => ({
  kind: 'table',
  page: 4,
  sideways: true,
  caption: 'Table 1: Wells',
  rows,
  columns,
  header_rows: 1,
  ...more,
});

const EVERY: [string, Block[]][] = [
  ['nothing', []],
  ['an empty paragraph', [line('')]],
  ['a paragraph with no runs', [line('', { runs: [] })]],
  [
    'every mark',
    [
      line('', {
        runs: [
          run('a'),
          run('b', { bold: true }),
          run('c', { italic: true }),
          run('d', { underline: true }),
          run('e', { raised: true }),
          run('f', { lowered: true }),
          run('g', { unsure: true }),
          run('h', {
            bold: true,
            italic: true,
            underline: true,
            raised: true,
            lowered: true,
            unsure: true,
          }),
        ],
      }),
    ],
  ],
  [
    'runs that look the same, and empty ones',
    [line('', { runs: [run('a'), run('b'), run(''), run('', { bold: true })] })],
  ],
  ['spaces, tabs and lines', [line('  a \t b\n\nc\u00a0 d \n')]],
  [
    'every layout',
    (['normal', 'centre', 'left', 'hanging'] as const).map((layout) => line('x', { layout })),
  ],
  [
    'markers and places',
    [
      line('x', { marker: '(iv)', layout: 'hanging', page: 7, sideways: true }),
      line('y', { marker: '\u2022' }),
    ],
  ],
  ['fields that were left out', [{ kind: 'paragraph', runs: [{ text: 'x' }] } as Paragraph]],
  ['a field from a newer API', [{ ...line('x'), later: { deep: [1] } } as Block]],
  ['a block from a newer API', [{ kind: 'quote', text: 'x' } as unknown as Block]],
  [
    'a figure',
    [
      {
        kind: 'figure',
        page: 2,
        sideways: true,
        caption: 'Figure 1\nMap',
        picture: 'abc',
        width_cm: 13.37,
      },
    ],
  ],
  [
    'a figure with an empty title',
    [{ kind: 'figure', page: null, sideways: false, caption: '', picture: 'abc', width_cm: 100 }],
  ],
  [
    'contents lists',
    (['headings', 'tables', 'figures'] as const).map((of) => ({
      kind: 'contents',
      of,
      page: 3,
      sideways: false,
    })),
  ],
  [
    'a plain table',
    [
      table(
        [
          [cell('a'), cell('b')],
          [cell('c\nd\n'), cell('', { unsure: true })],
        ],
        2,
      ),
    ],
  ],
  [
    'joined cells',
    [
      table(
        [
          [cell('a', { down: 2 }), cell('b', { across: 2 })],
          [cell('c'), cell('d')],
          [cell('e', { across: 3, down: 2 })],
          [],
        ],
        3,
        { header_rows: 2, caption: null },
      ),
    ],
  ],
  [
    'a table with places left out',
    [table([[cell('a')], [cell('b', { down: 2 }), cell('c')], []], 4, { header_rows: 0 })],
  ],
  ['more header rows than rows', [table([[cell('a')]], 1, { header_rows: 9 })]],
  ['a table with no rows', [table([], 3)]],
  [
    'a table too large to edit',
    [
      table(
        Array.from({ length: 301 }, () => Array.from({ length: 10 }, () => cell('1'))),
        10,
      ),
    ],
  ],
];

test.each(EVERY)('%s comes back exactly', (_, blocks) => {
  const before = structuredClone(blocks);
  open(blocks);
  expect(now()).toStrictEqual(before);
});

test('changing one block leaves every other one exactly as it was', () => {
  const blocks = EVERY.flatMap(([, some]) => some);
  const before = structuredClone(blocks);
  open([line('first'), ...blocks]).commands.insertContentAt(6, ' typed');
  const [first, ...rest] = now();
  expect(first).toStrictEqual(line('first typed'));
  expect(rest).toStrictEqual(before);
});

test('typing keeps the marks, the marker and the place in the file', () => {
  const own = { marker: '2.', layout: 'hanging', page: 7, sideways: true } as const;
  open([line('', { ...own, runs: [run('a'), run('bc', { bold: true })] })]);
  editor?.view.dispatch(editor.state.tr.insertText('X', 3));
  expect(now()).toStrictEqual([line('', { ...own, runs: [run('a'), run('bXc', { bold: true })] })]);
});

test('a changed table keeps its joined cells, header rows, title and doubts', () => {
  const rows = [
    [cell('a', { down: 2 }), cell('b', { across: 2 })],
    [cell('c'), cell('d')],
    [cell('e', { across: 3, unsure: true })],
  ];
  const e = open([table(rows, 3, { header_rows: 2 })]);
  let at = 0;
  e.state.doc.descendants((node, pos) => {
    if (node.text === 'd') at = pos + 1;
  });
  e.chain().setTextSelection(at).insertContent('!').run();
  rows[1] = [cell('c'), cell('d!')];
  expect(now()).toStrictEqual([table(rows, 3, { header_rows: 2 })]);
  e.commands.addRowAfter();
  expect(now()[0]).toMatchObject({ columns: 3, rows: { length: 4 }, header_rows: 2 });
  e.commands.addColumnAfter();
  expect(now()[0]).toMatchObject({ columns: 4 });
});

test('a new section starts empty, and stays empty until something is typed', () => {
  open([]);
  expect(now()).toEqual([]);
  editor?.commands.insertContent('Hello');
  expect(now()).toEqual([line('Hello')]);
});

test('text pasted from Word or a web page becomes paragraphs and lists', () => {
  open([]).commands.insertContent(
    '<h2>Title</h2><ul><li><p>one</p></li></ul><ol><li>x</li><li><b>y</b></li></ol><script>bad()</script>',
  );
  expect(now().map((b) => b.kind === 'paragraph' && [b.marker, b.runs.map((r) => r.text)])).toEqual(
    [
      [null, ['Title']],
      ['\u2022', ['one']],
      ['1.', ['x']],
      ['2.', ['y']],
    ],
  );
});

test('changing a table with places left out fills them, so that BRAINS accepts it', () => {
  const e = open([table([[cell('a')], [cell('b', { down: 2 }), cell('c')], []], 4)]);
  e.view.dispatch(e.state.tr.insertText('!', e.state.doc.content.size - 4));
  const [now4] = now() as Table[];
  expect(now4?.columns).toBe(4);
  expect(now4?.rows.map((row) => row.length)).toEqual([4, 4, 3]);
});
