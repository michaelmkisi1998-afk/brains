'use client';

import { EditorContent, useEditor } from '@tiptap/react';
import { type ReactNode, useRef, useState } from 'react';
import { Button } from '@/components/button';
import type { Block, Cite } from '@/lib/blocks';
import { words } from '@/lib/words';
import { CiteDialog } from './cite-dialog';
import { chosenCite } from './cite-node';
import { citeNode, toBlocks, toDoc } from './convert';
import { extensions } from './schema';
import { Toolbar } from './toolbar';
import { type AskLooks, useLooks } from './use-looks';

/** One section on paper. Tells the page about every change, already in our own form. */
export function TextEditor({
  project,
  document,
  blocks,
  label,
  change,
  looks,
  secure,
  state,
  children,
}: {
  project: string;
  document: string;
  /** Only the first text. To show another, give the editor a new key. */
  blocks: Block[];
  label: string;
  change: (blocks: Block[]) => void;
  looks: AskLooks;
  secure: () => void;
  state: ReactNode;
  children: ReactNode;
}) {
  const bar = useRef<HTMLDivElement>(null);
  const [citing, setCiting] = useState<{ cite?: Cite; at: number }>();
  const [first] = useState(() => ({
    extensions: extensions(project, () => cite()),
    content: toDoc(blocks),
  }));
  const editor = useEditor({
    ...first,
    immediatelyRender: false,
    enableInputRules: false,
    enablePasteRules: false,
    editorProps: {
      attributes: { role: 'textbox', 'aria-multiline': 'true', 'aria-label': label },
      handleKeyDown: (_, event) => {
        if (event.altKey && event.key === 'F10') {
          bar.current?.querySelector<HTMLElement>('[tabindex="0"]')?.focus();
          return true;
        }
        return false;
      },
    },
    onUpdate: ({ editor: now }) => change(toBlocks(now.getJSON())),
  });
  const { problem, again } = useLooks(editor, looks);
  const open = useRef(editor);
  open.current = editor;
  /** The citation that is chosen, or a new one behind the words that are chosen. */
  const cite = () => {
    const state = open.current?.state;
    if (state) setCiting(chosenCite(state) ?? { at: state.selection.to });
  };
  const put = (next: Cite) => {
    if (!editor || !citing) return;
    const chain = editor.chain();
    // Its old words stay until BRAINS has sent the new ones.
    if (citing.cite) {
      const at = citing.at;
      chain.command(({ tr }) => {
        tr.setNodeMarkup(at, null, { ...tr.doc.nodeAt(at)?.attrs, cite: next });
        return true;
      });
    } else chain.insertContentAt(citing.at, citeNode(next));
    setCiting(undefined);
    chain
      .setTextSelection(citing.at + 1)
      .focus()
      .run();
  };
  return (
    // biome-ignore lint/a11y/noStaticElementInteractions: Ctrl+S works anywhere in the section.
    <div
      onKeyDown={(e) => {
        if ((e.ctrlKey || e.metaKey) && !e.altKey && e.key.toLowerCase() === 's') {
          e.preventDefault();
          if (!e.repeat) secure();
        }
      }}
    >
      <div className="sticky top-0 z-10 mb-3 flex items-start justify-between gap-x-3 border border-raised bg-panel max-sm:flex-col-reverse">
        {editor && <Toolbar editor={editor} cite={cite} bar={bar} />}
        {state}
      </div>
      {problem && (
        <div role="status" className="mb-3 border-l-[3px] border-brass bg-panel p-3">
          <p>{words.cites.waiting}</p>
          <Button label={words.cites.again} kind="quiet" onClick={again} className="mt-2" />
        </div>
      )}
      {citing && (
        <CiteDialog
          project={project}
          document={document}
          cite={citing.cite}
          save={put}
          remove={() => {
            setCiting(undefined);
            editor
              ?.chain()
              .deleteRange({ from: citing.at, to: citing.at + 1 })
              .focus()
              .run();
          }}
          close={() => {
            setCiting(undefined);
            editor?.commands.focus();
          }}
        />
      )}
      <div className="paper">
        {children}
        <EditorContent editor={editor} />
      </div>
    </div>
  );
}
