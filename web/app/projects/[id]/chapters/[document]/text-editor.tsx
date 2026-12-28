'use client';

import { EditorContent, useEditor } from '@tiptap/react';
import { type ReactNode, useRef, useState } from 'react';
import type { Block } from '@/lib/blocks';
import { toBlocks, toDoc } from './convert';
import { extensions } from './schema';
import { Toolbar } from './toolbar';

/** One section on paper. Tells the page about every change, already in our own form. */
export function TextEditor({
  project,
  blocks,
  label,
  change,
  secure,
  state,
  children,
}: {
  project: string;
  /** Only the first text. To show another, give the editor a new key. */
  blocks: Block[];
  label: string;
  change: (blocks: Block[]) => void;
  secure: () => void;
  state: ReactNode;
  children: ReactNode;
}) {
  const bar = useRef<HTMLDivElement>(null);
  const [first] = useState(() => ({ extensions: extensions(project), content: toDoc(blocks) }));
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
        {editor && <Toolbar editor={editor} bar={bar} />}
        {state}
      </div>
      <div className="paper">
        {children}
        <EditorContent editor={editor} />
      </div>
    </div>
  );
}
