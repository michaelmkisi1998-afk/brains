import { Editor } from '@tiptap/core';
import { afterEach, expect, test } from 'vitest';
import type { Block, Cell, Cite, Paragraph, Run, Table } from '@/lib/blocks';
import { sameBlock } from '@/lib/blocks';
import { chosenCite, citesIn } from './cite-node';
import { citeNode, toBlocks, toDoc, UNSTYLED } from './convert';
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

const [DRY, PUMPS] = [
  '0193f1c2-0000-7000-8000-000000000001',
  '0193f1c2-0000-7000-8000-000000000002',
];
const cite = (id: string, more: Partial<Cite> = {}): Cite => ({
  id,
  sources: [{ reference_id: DRY as string, locator: '' }],
  narrative: false,
  ...more,
});
const two = cite('c-2', {
  sources: [
    { reference_id: DRY as string, locator: 'p. 23' },
    { reference_id: PUMPS as string, locator: '' },
  ],
  narrative: true,
});
const cited = [
  run('Wells fail '),
  run('(Komba, 2020)', { cite: cite('c-1') }),
  run(', and so do pumps ('),
  run('Otieno ', { cite: two }),
  run('et al.', { cite: two, italic: true }),
  run('7', { cite: two, raised: true }),
  run(').'),
];

const EVERY: [string, Block[]][] = [
  ['citations, with their names, places and looks', [line('', { runs: cited })]],
  [
    'two citations side by side, and one as BRAINS sends it',
    [
      line('', {
        runs: [
          run('(1)', { cite: cite('a') }),
          run('(2)', { cite: cite('b') }),
          run('.', { cite: null }),
        ],
      }),
    ],
  ],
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
    (['headings', 'tables', 'figures', 'references'] as const).map((of) => ({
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

test('typing around citations leaves every one of them whole, with its source', () => {
  const e = open([line('', { runs: cited })]);
  e.commands.insertContentAt(1, 'Many ');
  e.commands.insertContentAt(e.state.doc.content.size - 1, ' Here too.');
  const [, second] = citesIn(e.state.doc);
  e.commands.insertContentAt((second?.at ?? 0) + 1, 'x');
  const after = structuredClone(cited);
  after[0] = run('Many Wells fail ');
  after[6] = run('x). Here too.');
  expect(now()).toStrictEqual([line('', { runs: after })]);
});

test('the words of a citation cannot be typed in, and it goes only as a whole', () => {
  const e = open([line('', { runs: cited })]);
  const [first] = citesIn(e.state.doc);
  const at = first?.at ?? 0;
  e.commands.setNodeSelection(at);
  expect(chosenCite(e.state)?.cite).toEqual(cite('c-1'));
  const typed = e.view.someProp('handleTextInput', (f) =>
    f(e.view, at, at + 1, 'z', () => e.state.tr),
  );
  expect(typed).toBe(true);
  expect(now()[0]).toMatchObject({
    runs: [cited[0], cited[1], { text: 'z, and so do pumps (' }, {}, {}, {}, {}],
  });
  e.commands.setNodeSelection(at);
  e.commands.deleteSelection();
  expect(citesIn(e.state.doc).map((one) => one.cite.id)).toEqual(['c-2']);
});

test('a new citation is kept before anybody has said how it looks', () => {
  const e = open([line('Dry.')]);
  e.commands.insertContentAt(4, citeNode(cite('new')));
  expect(now()).toStrictEqual([
    line('', { runs: [run('Dry'), run(UNSTYLED, { cite: cite('new') }), run('.')] }),
  ]);
});

/** The browser stand-in has no clipboard, so the paste brings an event of its own. */
const paste = (e: Editor, html: string) =>
  e.view.pasteHTML(html, new Event('paste') as ClipboardEvent);
const copied = (id: string, more = {}) =>
  `<span data-cite='${JSON.stringify({ ...cite(id), ...more })}'>(Komba, 2020)</span>`;

test('a citation that is moved keeps its name, and a copy gets a new one', () => {
  const e = open([line('', { runs: [run('a'), run('(1)', { cite: cite('here') })] })]);
  e.commands.setTextSelection(1);
  paste(e, `<p>${copied('here')}${copied('moved')}</p>`);
  const ids = citesIn(e.state.doc).map((one) => one.cite.id);
  expect(ids).toHaveLength(3);
  expect(new Set(ids).size).toBe(3);
  expect(ids[0]).not.toBe('here');
  expect(ids.slice(1)).toEqual(['moved', 'here']);
});

test('a citation in pasted text that BRAINS would refuse becomes ordinary words', () => {
  const e = open([]);
  paste(
    e,
    `<p>${copied('x', { sources: [] })}${copied('not a name')}<span data-cite="{">y</span></p>`,
  );
  expect(citesIn(e.state.doc)).toEqual([]);
  expect(now()).toEqual([line('(Komba, 2020)(Komba, 2020)y')]);
});

test('a citation pasted into a table leaves its words there', () => {
  const e = open([table([[cell('a')]], 1)]);
  let at = 0;
  e.state.doc.descendants((node, pos) => {
    if (node.text === 'a') at = pos + 1;
  });
  e.commands.setTextSelection(at);
  paste(e, copied('x'));
  expect((now()[0] as Table).rows[0]?.[0]?.text).toBe('a(Komba, 2020)');
});

test('what the API fills in for a citation makes no difference', () => {
  const short = { id: 'c', sources: [{ reference_id: DRY }] } as Cite;
  const a = line('', { runs: [run('x', { cite: short }), run('y', { cite: null })] });
  const b = line('', { runs: [run('x', { cite: cite('c') }), run('y')] });
  expect(sameBlock(a, b)).toBe(true);
});
