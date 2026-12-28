import type { Editor } from '@tiptap/core';
import type { Transaction } from '@tiptap/pm/state';

/** Lists are paragraphs with a marker, because that is how a file's own numbering is kept. */

export const BULLET = '\u2022';

/** "4." after "3.", "(c)" after "(b)". Other markers are not guessed. */
export function nextMarker(marker: string | null): string | null {
  if (!marker) return null;
  if (!/[a-z0-9]/i.test(marker)) return marker;
  const [, start = '', number, letter, end = ''] =
    /^(.*?)(?:(\d+)|\b([a-hj-uwy]))(\W*)$/i.exec(marker) ?? [];
  if (number) return `${start}${Number(number) + 1}${end}`;
  if (letter) return `${start}${String.fromCharCode(letter.charCodeAt(0) + 1)}${end}`;
  return null;
}

const line = (editor: Editor) => {
  const { $from, empty } = editor.state.selection;
  const node = $from.parent;
  return node.type.name === 'paragraph' ? { node, at: $from.before(), $from, empty } : undefined;
};

/** Enter on an empty item ends the list. */
export function exitList(editor: Editor): boolean {
  const here = line(editor);
  return !!here?.node.attrs.marker && !here.node.content.size && clear(editor);
}

const clear = (editor: Editor) =>
  editor.commands.updateAttributes('paragraph', { marker: null, layout: 'normal' });

/** Backspace at the start of an item takes away its marker first. */
export function dropMarker(editor: Editor): boolean {
  const here = line(editor);
  return !!here?.node.attrs.marker && here.empty && !here.$from.parentOffset && clear(editor);
}

/** Enter in an item makes the next one, and moves on the numbers that follow it. */
export function addMarker(editor: Editor): boolean {
  const marker = line(editor)?.node.attrs.marker;
  if (!marker) return false;
  return editor
    .chain()
    .splitBlock()
    .command(({ tr }) => {
      const at = tr.selection.$from.before();
      const next = nextMarker(marker);
      tr.setNodeAttribute(at, 'marker', next);
      if (next && next !== marker) moveOn(tr, at, next);
      return true;
    })
    .run();
}

function moveOn(tr: Transaction, from: number, marker: string) {
  let taken: string | null = marker;
  let at = from + (tr.doc.nodeAt(from)?.nodeSize ?? 0);
  while (taken) {
    const node = tr.doc.nodeAt(at);
    if (node?.type.name !== 'paragraph' || node.attrs.marker !== taken) return;
    taken = nextMarker(taken);
    tr.setNodeAttribute(at, 'marker', taken);
    at += node.nodeSize;
  }
}

/** Turns the chosen paragraphs into a list, or back into plain ones if they all are one. */
export function toggleList(editor: Editor, kind: 'bullets' | 'numbers'): boolean {
  return editor
    .chain()
    .focus()
    .command(({ tr }) => {
      const found: { at: number; marker: string | null }[] = [];
      tr.doc.nodesBetween(tr.selection.from, tr.selection.to, (node, at) => {
        if (node.type.name === 'paragraph') found.push({ at, marker: node.attrs.marker });
        return false;
      });
      const bullet = (marker: string | null) => marker === BULLET;
      const done = found.every(({ marker }) =>
        kind === 'bullets' ? bullet(marker) : !!marker && !bullet(marker),
      );
      for (const [n, { at }] of found.entries()) {
        tr.setNodeAttribute(at, 'marker', done ? null : kind === 'bullets' ? BULLET : `${n + 1}.`);
        tr.setNodeAttribute(at, 'layout', done ? 'normal' : 'hanging');
      }
      return found.length > 0;
    })
    .run();
}
