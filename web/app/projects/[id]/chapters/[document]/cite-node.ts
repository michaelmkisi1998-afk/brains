import { Node } from '@tiptap/core';
import { type DOMOutputSpec, Fragment, type Node as Piece, Slice } from '@tiptap/pm/model';
import { type EditorState, NodeSelection, Plugin, TextSelection } from '@tiptap/pm/state';
import type { EditorView } from '@tiptap/pm/view';
import type { Cite, Run } from '@/lib/blocks';
import { UNSTYLED } from './convert';

/**
 * A citation in the text. It holds which source is meant. Its words come from BRAINS, in the style
 * of the university, so nobody can type in them. They are chosen, changed or removed as a whole.
 */
export const CiteNode = (open: () => void) =>
  Node.create({
    name: 'cite',
    group: 'inline',
    inline: true,
    atom: true,
    addAttributes: () => ({
      cite: {
        default: null,
        parseHTML: citeIn,
        renderHTML: (a: Record<string, unknown>) => ({ 'data-cite': JSON.stringify(a.cite) }),
      },
      runs: {
        default: [],
        rendered: false,
        parseHTML: (e: HTMLElement) => [{ text: e.textContent || UNSTYLED }],
      },
    }),
    parseHTML: () => [
      { tag: 'span[data-cite]', getAttrs: (e) => (citeIn(e as HTMLElement) ? null : false) },
    ],
    renderHTML: ({ node, HTMLAttributes }) => [
      'span',
      HTMLAttributes,
      ...(lettersIn(node) ? (node.attrs.runs as Run[]).map(shown) : [UNSTYLED]),
    ],
    renderText: ({ node }) => lettersIn(node),
    addProseMirrorPlugins: () => [
      new Plugin({
        props: {
          // Enter opens the one that is chosen. The editor itself does not hear Enter on Android.
          handleDOMEvents: {
            keydown: (view, event) => {
              if (event.key !== 'Enter' || !chosenCite(view.state)) return false;
              event.preventDefault();
              open();
              return true;
            },
          },
          handleClickOn: (view, _pos, node, at, _event, direct) => {
            if (!direct || node.type.name !== 'cite') return false;
            view.dispatch(view.state.tr.setSelection(NodeSelection.create(view.state.doc, at)));
            open();
            return true;
          },
          // A letter typed on a chosen citation goes behind it, and does not take its place.
          handleTextInput: (view, _from, to, text) => {
            if (!chosenCite(view.state)) return false;
            const tr = view.state.tr.insertText(text, to);
            view.dispatch(tr.setSelection(TextSelection.create(tr.doc, to + text.length)));
            return true;
          },
          transformPasted: arrive,
        },
      }),
    ],
  });

/** The citation that is chosen now, and its place. */
export function chosenCite({ selection }: EditorState) {
  return selection instanceof NodeSelection && selection.node.type.name === 'cite'
    ? { cite: selection.node.attrs.cite as Cite, at: selection.from }
    : undefined;
}

export function citesIn(doc: Piece) {
  const found: { cite: Cite; runs: Run[]; at: number }[] = [];
  doc.descendants((node, at) => {
    const { cite, runs } = node.attrs;
    if (node.type.name === 'cite') found.push({ cite, runs, at });
  });
  return found;
}

const lettersIn = (node: Piece) => (node.attrs.runs as Run[]).map((run) => run.text).join('');

const TAGS = [
  ['bold', 'strong'],
  ['italic', 'em'],
  ['underline', 'u'],
  ['raised', 'sup'],
  ['lowered', 'sub'],
] as const;
const shown = (run: Run): DOMOutputSpec =>
  TAGS.reduce<DOMOutputSpec>(
    (inside, [name, tag]) => (run[name] ? [tag, inside] : inside),
    ['span', run.text],
  );

/** Pasted text may hold anything, and BRAINS refuses a whole section for one wrong citation. */
function citeIn(element: HTMLElement): Cite | null {
  let found: Partial<Cite> | null;
  try {
    found = JSON.parse(element.getAttribute('data-cite') ?? 'null');
  } catch {
    return null;
  }
  if (typeof found?.id !== 'string' || !/^[\w-]{1,64}$/.test(found.id)) return null;
  const { id, sources, narrative } = found;
  if (!Array.isArray(sources) || !sources.length || sources.length > 20) return null;
  const right = sources.every(
    (one) =>
      /^[\da-f]{8}(-[\da-f]{4}){3}-[\da-f]{12}$/i.test(one?.reference_id) &&
      (one.locator === undefined || (typeof one.locator === 'string' && one.locator.length <= 100)),
  );
  if (!right) return null;
  return {
    id,
    sources: sources.map(({ reference_id, locator = '' }) => ({ reference_id, locator })),
    narrative: narrative === true,
  };
}

/** A copy gets a name of its own. Where no citation can stand, such as in a table, its words do. */
function arrive(slice: Slice, view: EditorView): Slice {
  const { doc, schema, selection } = view.state;
  const { $from } = selection;
  const fits = !Array.from({ length: $from.depth + 1 }, (_, n) => $from.node(n)).some((node) =>
    ['figure', 'tableBlock'].includes(node.type.name),
  );
  const here = new Set(citesIn(doc).map(({ cite }) => cite.id));
  const change = (some: Fragment): Fragment => {
    const out: Piece[] = [];
    some.forEach((node) => {
      if (node.type.name !== 'cite') {
        out.push(node.isText ? node : node.copy(change(node.content)));
      } else if (!fits) out.push(schema.text(lettersIn(node) || UNSTYLED));
      else {
        const { cite } = node.attrs;
        const id = here.has(cite.id) ? crypto.randomUUID() : cite.id;
        here.add(id);
        out.push(node.type.create({ ...node.attrs, cite: { ...cite, id } }, null, node.marks));
      }
    });
    return Fragment.fromArray(out);
  };
  return new Slice(change(slice.content), slice.openStart, slice.openEnd);
}
