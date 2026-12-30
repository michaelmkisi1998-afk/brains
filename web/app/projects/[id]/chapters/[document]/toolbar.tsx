'use client';

import { type Editor, useEditorState } from '@tiptap/react';
import * as Icon from 'lucide-react';
import { type KeyboardEvent, type RefObject, useState } from 'react';
import type { Paragraph } from '@/lib/blocks';
import { words } from '@/lib/words';
import { chosenCite } from './cite-node';
import { toNode } from './convert';
import { BULLET, toggleList } from './lists';
import { below } from './schema';

const w = words.tools;
type Layout = Paragraph['layout'];
type Tool = {
  name: string;
  icon: Icon.LucideIcon;
  run: () => unknown;
  on?: boolean;
  off?: boolean;
};

const blank = { text: '', across: 1, down: 1, unsure: false };
const NEW_TABLE = toNode({
  kind: 'table',
  sideways: false,
  columns: 3,
  header_rows: 1,
  rows: [1, 2, 3].map(() => [blank, blank, blank]),
});

/** One stop for the Tab key. Arrows move inside it, and Esc goes back to the text. */
export function Toolbar({
  editor,
  cite,
  bar,
}: {
  editor: Editor;
  /** Opens the citation that is chosen, or a new one. */
  cite: () => void;
  bar: RefObject<HTMLDivElement | null>;
}) {
  const [stop, setStop] = useState(0);
  const now = useEditorState({
    editor,
    selector: ({ editor: e }) => {
      const { layout, marker } = e.getAttributes('paragraph') as Partial<Paragraph>;
      return {
        layout,
        marker,
        marks: ['bold', 'italic', 'underline', 'raised', 'lowered'].filter((m) => e.isActive(m)),
        unsure:
          e.isActive('unsure') ||
          ['tableCell', 'tableHeader'].some((c) => e.isActive(c, { unsure: true })),
        cite: !!chosenCite(e.state),
        table: e.isActive('table'),
        undo: e.can().undo(),
        redo: e.can().redo(),
      };
    },
  });
  const { marker } = now;
  const chain = () => editor.chain().focus();
  const mark = (
    name: 'bold' | 'italic' | 'underline' | 'raised' | 'lowered',
    icon: Icon.LucideIcon,
  ) => ({
    name: w[name],
    icon,
    on: now.marks.includes(name),
    off: now.layout === undefined,
    run: () => chain().toggleMark(name).run(),
  });
  const tools: Tool[] = [
    mark('bold', Icon.Bold),
    mark('italic', Icon.Italic),
    mark('underline', Icon.Underline),
    mark('raised', Icon.Superscript),
    mark('lowered', Icon.Subscript),
    {
      name: w.bullets,
      icon: Icon.List,
      on: marker === BULLET,
      off: now.layout === undefined,
      run: () => toggleList(editor, 'bullets'),
    },
    {
      name: w.numbers,
      icon: Icon.ListOrdered,
      on: !!marker && marker !== BULLET,
      off: now.layout === undefined,
      run: () => toggleList(editor, 'numbers'),
    },
    {
      name: now.cite ? words.cites.toolChange : words.cites.tool,
      icon: Icon.Quote,
      off: now.layout === undefined,
      run: cite,
    },
    {
      name: w.table,
      icon: Icon.Table,
      off: now.table,
      run: () => {
        const { $to } = editor.state.selection;
        chain()
          .insertContentAt($to.depth ? $to.after(1) : $to.pos, NEW_TABLE)
          .run();
      },
    },
    { name: w.below, icon: Icon.CornerDownLeft, run: () => below(editor) },
    { name: w.undo, icon: Icon.Undo2, off: !now.undo, run: () => chain().undo().run() },
    { name: w.redo, icon: Icon.Redo2, off: !now.redo, run: () => chain().redo().run() },
  ];
  if (now.unsure) {
    tools.push({
      name: w.checked,
      icon: Icon.Check,
      run: () =>
        chain()
          .extendMarkRange('unsure')
          .unsetMark('unsure')
          .updateAttributes('tableCell', { unsure: false })
          .updateAttributes('tableHeader', { unsure: false })
          .run(),
    });
  }
  const table: Tool[] = now.table
    ? [
        { name: w.rowAbove, icon: Icon.ArrowUpToLine, run: () => chain().addRowBefore().run() },
        { name: w.rowBelow, icon: Icon.ArrowDownToLine, run: () => chain().addRowAfter().run() },
        {
          name: w.columnLeft,
          icon: Icon.ArrowLeftToLine,
          run: () => chain().addColumnBefore().run(),
        },
        {
          name: w.columnRight,
          icon: Icon.ArrowRightToLine,
          run: () => chain().addColumnAfter().run(),
        },
        { name: w.dropRow, icon: Icon.FoldVertical, run: () => chain().deleteRow().run() },
        { name: w.dropColumn, icon: Icon.FoldHorizontal, run: () => chain().deleteColumn().run() },
        { name: w.join, icon: Icon.TableCellsMerge, run: () => chain().mergeCells().run() },
        { name: w.split, icon: Icon.TableCellsSplit, run: () => chain().splitCell().run() },
        { name: w.header, icon: Icon.PanelTop, run: () => chain().toggleHeaderRow().run() },
        { name: w.dropTable, icon: Icon.Trash2, run: () => chain().deleteNode('tableBlock').run() },
      ]
    : [];
  const all = [...tools, ...table];
  const here = Math.min(stop || (now.layout === undefined ? 1 : 0), all.length);

  function onKeyDown(event: KeyboardEvent<HTMLDivElement>) {
    if (event.key === 'Escape') {
      event.preventDefault();
      return editor.commands.focus();
    }
    const steps: Record<string, number> = { ArrowRight: 1, ArrowLeft: -1 };
    const step = steps[event.key];
    if (!step) return;
    event.preventDefault();
    const items = [...event.currentTarget.querySelectorAll<HTMLElement>('[data-tool]')];
    const shown = items.filter((item) => item.offsetParent);
    const at = shown.indexOf(document.activeElement as HTMLElement);
    const next = shown[(at + step + shown.length) % shown.length];
    if (!next) return;
    setStop(items.indexOf(next));
    next.focus();
  }

  const button = (tool: Tool, n: number) => (
    <button
      key={tool.name}
      type="button"
      data-tool
      tabIndex={here === n ? 0 : -1}
      aria-label={tool.name}
      title={tool.name}
      aria-pressed={tool.on}
      aria-disabled={tool.off || undefined}
      onMouseDown={(e) => e.preventDefault()} // The words stay selected.
      onClick={() => {
        setStop(n);
        if (!tool.off) tool.run();
      }}
      className="flex size-12 shrink-0 cursor-pointer items-center justify-center border-b-[3px] border-transparent hover:bg-raised aria-disabled:cursor-default aria-disabled:opacity-40 aria-pressed:border-brass aria-pressed:bg-raised"
    >
      <tool.icon aria-hidden="true" size={20} />
    </button>
  );
  return (
    <div
      ref={bar}
      role="toolbar"
      tabIndex={-1}
      aria-label={w.bar}
      onKeyDown={onKeyDown}
      className="flex min-w-0 items-center max-sm:w-full max-sm:overflow-x-auto sm:flex-wrap"
    >
      <select
        data-tool
        tabIndex={here === 0 ? 0 : -1}
        aria-label={w.layout}
        value={now.layout ?? 'normal'}
        disabled={now.layout === undefined}
        onChange={(e) =>
          chain()
            .updateAttributes('paragraph', { layout: e.target.value as Layout })
            .run()
        }
        className="min-h-12 bg-raised px-3 disabled:opacity-40"
      >
        {Object.entries(w.layouts).map(([value, text]) => (
          <option key={value} value={value}>
            {text}
          </option>
        ))}
      </select>
      {tools.map((tool, n) => button(tool, n + 1))}
      {now.table && (
        // biome-ignore lint/a11y/useSemanticElements: a fieldset cannot be a part of a toolbar row.
        <div
          role="group"
          aria-label={w.inTable}
          className="flex flex-wrap border-l border-line max-sm:hidden"
        >
          {table.map((tool, n) => button(tool, n + 1 + tools.length))}
        </div>
      )}
      {now.table && <p className="min-w-60 px-3 text-small sm:hidden">{words.editor.phone}</p>}
    </div>
  );
}
