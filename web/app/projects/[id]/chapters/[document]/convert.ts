import type { JSONContent } from '@tiptap/core';
import type { Block, Cell, Cite, Figure, Paragraph, Run, Table } from '@/lib/blocks';
import { print, sameBlock } from '@/lib/blocks';

/**
 * Between our blocks and the editor's document.
 *
 * Every node carries the block it came from. If its words and form are still the same when the
 * text is saved, that very block goes back, so nothing the editor does not know can be lost.
 */

/** A bigger table would make every key slow. It is shown and kept, but not edited here. */
export const MOST_CELLS = 3000;

const MARKS = ['bold', 'italic', 'underline', 'raised', 'lowered', 'unsure'] as const;

export const toDoc = (blocks: Block[]): JSONContent => ({
  type: 'doc',
  content: blocks.length ? blocks.map(toNode) : [{ type: 'paragraph' }],
});

export function toBlocks(doc: JSONContent): Block[] {
  const nodes = doc.content ?? [];
  const blocks = nodes.map((node) => {
    const source = node.attrs?.source as Block | undefined;
    const now = fromNode(node);
    return source && sameBlock(now, fromNode(toNode(source))) ? source : now;
  });
  // The editor always needs a line to type on. An empty section has none.
  const [only] = nodes;
  const blank = nodes.length === 1 && only?.type === 'paragraph' && !only.content?.length;
  return blank && !only.attrs?.source && !only.attrs?.marker ? [] : blocks;
}

export function toNode(block: Block): JSONContent {
  const attrs = { source: block, page: block.page ?? null, sideways: block.sideways ?? false };
  switch (block.kind) {
    case 'paragraph': {
      const { layout, marker } = block;
      const content = withCites(block.runs);
      return {
        type: 'paragraph',
        attrs: { ...attrs, layout: layout ?? 'normal', marker: marker ?? null },
        content,
      };
    }
    case 'figure':
      return {
        type: 'figure',
        attrs: { ...attrs, picture: block.picture, width: block.width_cm },
        content: plain(block.caption ?? ''),
      };
    case 'table':
      if (!block.rows.length || block.rows.length * block.columns > MOST_CELLS) break;
      return {
        type: 'tableBlock',
        attrs,
        content: [
          { type: 'caption', content: plain(block.caption ?? '') },
          { type: 'table', content: rowsOf(block) },
        ],
      };
  }
  return { type: 'kept', attrs };
}

function fromNode(node: JSONContent): Block {
  const attrs = node.attrs ?? {};
  const place = { page: attrs.page ?? null, sideways: attrs.sideways ?? false };
  switch (node.type) {
    case 'paragraph':
      return {
        kind: 'paragraph',
        ...place,
        runs: runsOf(node.content),
        layout: attrs.layout ?? 'normal',
        marker: attrs.marker ?? null,
      } satisfies Paragraph;
    case 'figure':
      return {
        kind: 'figure',
        ...place,
        caption: lettersOf(node.content) || null,
        picture: attrs.picture,
        width_cm: attrs.width,
      } satisfies Figure;
    case 'tableBlock': {
      const [caption, table] = node.content ?? [];
      return {
        kind: 'table',
        ...place,
        ...tableOf(table),
        caption: lettersOf(caption?.content) || null,
      };
    }
    case 'kept':
      return attrs.source;
  }
  throw new Error(`The editor made something that cannot be saved: ${node.type}`);
}

// Words

/** Stands for a citation until BRAINS has said how the university writes it. */
export const UNSTYLED = '[\u2026]';

export const citeNode = (cite: Cite, runs = [{ text: UNSTYLED }] as Run[]): JSONContent => ({
  type: 'cite',
  attrs: { cite, runs },
});

/** A citation is one thing in the editor, however many runs its words have. */
function withCites(runs: Run[]): JSONContent[] {
  const out: JSONContent[] = [];
  let open: { cite: Cite; runs: Run[] } | undefined;
  for (const run of runs) {
    if (!run.cite) {
      open = undefined;
      out.push(...inline(run));
    } else if (open && print(open.cite) === print(run.cite)) open.runs.push(run);
    else {
      open = { cite: run.cite, runs: [run] };
      out.push(citeNode(open.cite, open.runs));
    }
  }
  return out;
}

function inline(run: Run): JSONContent[] {
  const marks = MARKS.filter((name) => run[name]).map((type) => ({ type }));
  return plain(run.text).map((node) => (marks.length ? { ...node, marks } : node));
}

const plain = (text: string): JSONContent[] =>
  text
    .split('\n')
    .flatMap((line, n) => [
      ...(n ? [{ type: 'hardBreak' }] : []),
      ...(line ? [{ type: 'text', text: line }] : []),
    ]);

const letters = (node: JSONContent) =>
  node.type === 'hardBreak' ? '\n' : (node.text ?? '').replaceAll('\0', '');
const lettersOf = (nodes?: JSONContent[]) => (nodes ?? []).map(letters).join('');

function runsOf(nodes: JSONContent[] = []): Run[] {
  const runs: Run[] = [];
  for (const node of nodes) {
    if (node.type === 'cite') {
      const { cite, runs: own } = node.attrs as { cite: Cite; runs: Run[] };
      for (const run of own) {
        const look = Object.fromEntries(MARKS.map((name) => [name, run[name] ?? false]));
        runs.push({ text: run.text, ...look, cite } as Run);
      }
      continue;
    }
    const on = new Set(node.marks?.map((mark) => mark.type));
    const look = Object.fromEntries(MARKS.map((name) => [name, on.has(name)]));
    const last = runs.at(-1);
    if (last && !last.cite && MARKS.every((name) => last[name] === look[name]))
      last.text += letters(node);
    else runs.push({ text: letters(node), ...look } as Run);
  }
  return runs;
}

// Tables

/** The editor needs every place in the grid to be filled. A file may leave some out at the end. */
function rowsOf(table: Table): JSONContent[] {
  const free = new Array<number>(table.columns).fill(0);
  return table.rows.map((row, y) => {
    const type = y < (table.header_rows ?? 1) ? 'tableHeader' : 'tableCell';
    let x = 0;
    const content = row.map((cell) => {
      while ((free[x] ?? 0) > y) x += 1;
      const { across = 1, down = 1 } = cell;
      free.fill(y + down, x, x + across);
      x += across;
      return cellNode(type, cell);
    });
    for (const [column, until] of free.entries()) {
      if (until > y) continue;
      free[column] = y + 1;
      content.push(cellNode(type, { text: '' }));
    }
    return { type: 'tableRow', content };
  });
}

const cellNode = (type: string, cell: Partial<Cell>): JSONContent => ({
  type,
  attrs: { colspan: cell.across ?? 1, rowspan: cell.down ?? 1, unsure: cell.unsure ?? false },
  content: (cell.text ?? '')
    .split('\n')
    .map((text) => ({ type: 'cellLine', content: text ? [{ type: 'text', text }] : [] })),
});

function tableOf(table?: JSONContent): Pick<Table, 'rows' | 'columns' | 'header_rows'> {
  const nodes = table?.content ?? [];
  const rows = nodes.map((row) =>
    (row.content ?? []).map(
      (cell): Cell => ({
        text: (cell.content ?? []).map((line) => lettersOf(line.content)).join('\n'),
        across: cell.attrs?.colspan ?? 1,
        down: cell.attrs?.rowspan ?? 1,
        unsure: cell.attrs?.unsure ?? false,
      }),
    ),
  );
  // A row with no cells of its own is covered by the cells above it, so it goes with them.
  const body = nodes.findIndex((row) => row.content?.some((cell) => cell.type !== 'tableHeader'));
  return {
    rows,
    columns: (rows[0] ?? []).reduce((sum, cell) => sum + cell.across, 0),
    header_rows: body < 0 ? rows.length : body,
  };
}
