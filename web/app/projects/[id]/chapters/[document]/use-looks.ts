import type { Editor } from '@tiptap/core';
import { useCallback, useEffect, useRef, useState } from 'react';
import { Refusal } from '@/lib/api';
import { type Cite, print, type Run } from '@/lib/blocks';
import { citesIn } from './cite-node';
import { UNSTYLED } from './convert';

export type AskLooks = (
  cites: Cite[],
  /** The text was only opened, and nothing in it was changed. */
  opening: boolean,
) => Promise<{ id: string; runs: Run[] }[]>;

const PAUSE = 300;
const lettersOf = (runs: Run[]) => runs.map((run) => run.text).join('');

/**
 * Keeps the words of the citations in the style of the university. Numbers and letters depend on
 * the whole document, so BRAINS works them out each time that a citation comes, goes or changes.
 */
export function useLooks(editor: Editor | null, ask: AskLooks) {
  const [problem, setProblem] = useState<Refusal>();
  const asking = useRef(ask);
  asking.current = ask;
  const look = useRef<() => Promise<void>>(async () => {});
  useEffect(() => {
    if (!editor) return;
    const cites = () => citesIn(editor.state.doc).map((one) => one.cite);
    let known = print(cites());
    let opening = true;
    let timer: ReturnType<typeof setTimeout> | undefined;
    let closed = false;
    look.current = async () => {
      const [wanted, now, quiet] = [cites(), known, opening];
      if (!wanted.length) return setProblem(undefined);
      try {
        const shown = await asking.current(wanted, quiet);
        // If the citations are others by now, a newer question is on its way.
        if (closed || known !== now) return;
        setProblem(undefined);
        show(editor, shown, quiet);
      } catch (error) {
        if (!(error instanceof Refusal)) throw error;
        if (!closed && known === now) setProblem(error);
      }
    };
    const changed = ({ transaction }: { transaction: { docChanged: boolean } }) => {
      if (!transaction.docChanged) return;
      const next = print(cites());
      if (next === known) return;
      known = next;
      opening = false;
      clearTimeout(timer);
      timer = setTimeout(() => look.current(), PAUSE);
    };
    const online = () => look.current();
    look.current();
    editor.on('transaction', changed);
    window.addEventListener('online', online);
    return () => {
      closed = true;
      clearTimeout(timer);
      editor.off('transaction', changed);
      window.removeEventListener('online', online);
    };
  }, [editor]);
  return { problem, again: useCallback(() => look.current(), []) };
}

function show(editor: Editor, shown: { runs: Run[] }[], opening: boolean) {
  const { tr } = editor.state;
  let unstyled = false;
  for (const [n, { cite, runs, at }] of citesIn(tr.doc).entries()) {
    const next = shown[n]?.runs ?? [];
    // BRAINS has no words for a source that it does not know, so the old ones stay.
    if (!next.length || print(next.map(plain)) === print(runs.map(plain))) continue;
    unstyled ||= lettersOf(runs) === UNSTYLED;
    tr.setNodeMarkup(at, null, { cite, runs: next });
  }
  if (!tr.docChanged) return;
  tr.setMeta('addToHistory', false);
  // Only looking at a text must not count as a change to it. The new look goes with the next one.
  if (opening && !unstyled) tr.setMeta('preventUpdate', true);
  editor.view.dispatch(tr);
}
const plain = ({ cite: _, ...run }: Run) => run;
