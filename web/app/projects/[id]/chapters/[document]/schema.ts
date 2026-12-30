import { type AnyExtension, type Editor, Extension, Mark, Node } from '@tiptap/core';
import { Document } from '@tiptap/extension-document';
import { HardBreak } from '@tiptap/extension-hard-break';
import { Table, TableCell, TableHeader, TableRow } from '@tiptap/extension-table';
import { Text } from '@tiptap/extension-text';
import { Gapcursor, Placeholder, UndoRedo } from '@tiptap/extensions';
import { pictureAt } from '@/lib/blocks';
import { words } from '@/lib/words';
import { CiteNode } from './cite-node';
import { addMarker, dropMarker, exitList } from './lists';

const w = words.editor;

/** Kept with every block, but never shown to other programs when it is copied. */
const place = {
  source: { default: null, rendered: false, keepOnSplit: false },
  page: { default: null, rendered: false },
  sideways: {
    default: false,
    parseHTML: (e: HTMLElement) => e.hasAttribute('data-sideways'),
    renderHTML: (a: Record<string, unknown>) => (a.sideways ? { 'data-sideways': '' } : {}),
  },
};
const data = (name: string, usual: string | null) => ({
  default: usual,
  parseHTML: (e: HTMLElement) => e.getAttribute(`data-${name}`) ?? usual,
  renderHTML: (a: Record<string, unknown>) =>
    a[name] === null || a[name] === usual ? {} : { [`data-${name}`]: a[name] },
});

const mark = (name: string, tag: string, parse: string[], key?: string) =>
  Mark.create({
    name,
    parseHTML: () => [tag, ...parse].map((t) => (t.includes('=') ? { style: t } : { tag: t })),
    renderHTML: () => [tag, 0],
    addKeyboardShortcuts() {
      return key ? { [key]: () => this.editor.commands.toggleMark(name) } : {};
    },
  });

/** Words read from a picture of the page. It never spreads to what is typed beside them. */
const Unsure = Mark.create({
  name: 'unsure',
  inclusive: false,
  parseHTML: () => [{ tag: 'mark[data-unsure]' }],
  renderHTML: () => ['mark', { 'data-unsure': '', title: words.unsure }, 0],
});

const Paragraph = Node.create({
  name: 'paragraph',
  priority: 1000,
  group: 'block',
  content: 'inline*',
  addAttributes: () => ({
    ...place,
    layout: data('layout', 'normal'),
    marker: data('marker', null),
  }),
  parseHTML: () => [
    { tag: 'li > p:first-child', getAttrs: (e) => listItem(e.parentElement as HTMLElement) },
    { tag: 'li', getAttrs: (e) => (e.querySelector('p') ? false : listItem(e as HTMLElement)) },
    { tag: 'p' },
  ],
  renderHTML: ({ HTMLAttributes }) => ['p', HTMLAttributes, 0],
  addKeyboardShortcuts() {
    return {
      Enter: () => exitList(this.editor) || addMarker(this.editor),
      Backspace: () => dropMarker(this.editor),
    };
  },
});

function listItem(item: HTMLElement) {
  const list = item.parentElement;
  const number = list?.nodeName === 'OL' ? [...list.children].indexOf(item) + 1 : 0;
  return { layout: 'hanging', marker: number ? `${number}.` : '\u2022' };
}

const Figure = (project: string) =>
  Node.create({
    name: 'figure',
    group: 'block',
    content: '(text | hardBreak)*',
    marks: '',
    isolating: true,
    addAttributes: () => ({
      ...place,
      picture: data('picture', null),
      width: {
        default: 12,
        parseHTML: (e: HTMLElement) => Number(e.getAttribute('data-width')) || 12,
        renderHTML: (a: Record<string, unknown>) => ({ 'data-width': a.width }),
      },
    }),
    parseHTML: () => [{ tag: 'figure[data-picture]', contentElement: 'figcaption' }],
    renderHTML: ({ node, HTMLAttributes }) => [
      'figure',
      HTMLAttributes,
      [
        'img',
        {
          src: pictureAt(project, node.attrs.picture),
          alt: words.paper.picture,
          contenteditable: 'false',
          style: `width: ${node.attrs.width}cm`,
        },
      ],
      ['figcaption', 0],
    ],
    // One picture has one title, so Enter goes on below it.
    addKeyboardShortcuts() {
      return { Enter: () => inside(this.editor, 'figure') && below(this.editor) };
    },
  });

/** A table with its title. The two always go together. */
const TableBlock = Node.create({
  name: 'tableBlock',
  group: 'block',
  content: 'caption table',
  isolating: true,
  addAttributes: () => place,
  parseHTML: () => [{ tag: 'div[data-table]' }],
  renderHTML: ({ HTMLAttributes }) => ['div', { ...HTMLAttributes, 'data-table': '' }, 0],
});
const Caption = Node.create({
  name: 'caption',
  content: '(text | hardBreak)*',
  marks: '',
  parseHTML: () => [{ tag: 'div[data-caption]' }],
  renderHTML: () => ['div', { 'data-caption': '' }, 0],
  addKeyboardShortcuts() {
    return { Enter: () => inside(this.editor, 'caption') };
  },
});

const CellLine = Node.create({
  name: 'cellLine',
  content: 'text*',
  marks: '',
  parseHTML: () => [{ tag: 'p', context: 'tableCell/|tableHeader/', priority: 1100 }],
  renderHTML: () => ['p', 0],
});
const cell = {
  content: 'cellLine+',
  addAttributes(this: { parent?: () => object }) {
    return {
      ...this.parent?.(),
      unsure: {
        default: false,
        parseHTML: (e: HTMLElement) => e.hasAttribute('data-unsure'),
        renderHTML: (a: Record<string, unknown>) =>
          a.unsure ? { 'data-unsure': '', title: words.unsure } : {},
      },
    };
  },
};

/** Something the editor shows and keeps, but cannot change. */
const Kept = Node.create({
  name: 'kept',
  group: 'block',
  atom: true,
  addAttributes: () => place,
  renderHTML: ({ node }) => {
    const { kind, of } = node.attrs.source ?? {};
    const text = kind === 'contents' ? words.paper.lists[of as 'headings'] : w.tooLarge;
    return ['div', { 'data-kept': '' }, text];
  },
});

export const inside = (editor: Editor, name: string) =>
  editor.state.selection.$from.parent.type.name === name;

/** A new line under the block the cursor is in, for example under a table. */
export function below(editor: Editor) {
  const { $from } = editor.state.selection;
  const at = $from.depth ? $from.after(1) : editor.state.selection.to;
  return editor
    .chain()
    .insertContentAt(at, { type: 'paragraph' })
    .setTextSelection(at + 1)
    .focus()
    .run();
}

/** Tab moves on to the next part of the page, except from one cell to the next. */
const Keys = Extension.create({
  name: 'keys',
  priority: 200,
  addKeyboardShortcuts() {
    return {
      Tab: () => this.editor.commands.goToNextCell(),
      'Shift-Tab': () => this.editor.commands.goToPreviousCell(),
    };
  },
});

export const extensions = (project: string, openCite = () => {}): AnyExtension[] => [
  Document,
  Text,
  HardBreak,
  Paragraph,
  mark('bold', 'strong', ['b', 'font-weight=bold', 'font-weight=700'], 'Mod-b'),
  mark('italic', 'em', ['i', 'font-style=italic'], 'Mod-i'),
  mark('underline', 'u', ['text-decoration=underline'], 'Mod-u'),
  mark('raised', 'sup', ['vertical-align=super']),
  mark('lowered', 'sub', ['vertical-align=sub']),
  Unsure,
  CiteNode(openCite),
  Figure(project),
  TableBlock,
  Caption,
  Table.extend({ group: '', addKeyboardShortcuts: () => ({}) }),
  TableRow,
  TableCell.extend(cell),
  TableHeader.extend(cell),
  CellLine,
  Kept,
  Keys,
  UndoRedo,
  Gapcursor,
  Placeholder.configure({
    includeChildren: true,
    showOnlyCurrent: false,
    placeholder: ({ editor, node }) => {
      if (node.type.name === 'caption') return w.tableTitle;
      if (node.type.name === 'figure') return w.pictureTitle;
      return editor.isEmpty && node.type.name === 'paragraph' ? w.empty : '';
    },
  }),
];
