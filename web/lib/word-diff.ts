import { type Block, type Paragraph, print, type Run, wordsIn } from './blocks';

/** What is different between two texts: the paragraphs first, then the words inside them. */

export type Mark = 'gone' | 'new';
export type MarkedRun = Run & { mark?: Mark };

const MOST = 4_000_000; // Comparisons. More would make a weak computer wait.
const ALIKE = 0.4; // The share of the same words from which two paragraphs are one that was changed.

/** The longest row of things that both lists have in the same order, as pairs of places. */
export function same(a: string[], b: string[]): [number, number][] {
  let start = 0;
  while (start < a.length && start < b.length && a[start] === b[start]) start++;
  let end = 0;
  while (
    end < Math.min(a.length, b.length) - start &&
    a[a.length - 1 - end] === b[b.length - 1 - end]
  ) {
    end++;
  }
  const pairs: [number, number][] = Array.from({ length: start }, (_, n) => [n, n]);
  const [n, m] = [a.length - start - end, b.length - start - end];
  if (n * m > 0 && n * m <= MOST) {
    const wide = m + 1;
    const most = new Uint32Array((n + 1) * wide);
    const at = (i: number, j: number) => most[i * wide + j] ?? 0;
    for (let i = n - 1; i >= 0; i--) {
      for (let j = m - 1; j >= 0; j--) {
        most[i * wide + j] =
          a[start + i] === b[start + j]
            ? at(i + 1, j + 1) + 1
            : Math.max(at(i + 1, j), at(i, j + 1));
      }
    }
    let [i, j] = [0, 0];
    while (i < n && j < m) {
      if (a[start + i] === b[start + j]) pairs.push([start + i++, start + j++]);
      else if (at(i + 1, j) >= at(i, j + 1)) i++;
      else j++;
    }
  }
  for (let k = end; k > 0; k--) pairs.push([a.length - k, b.length - k]);
  return pairs;
}

const pieces = (text: string) => text.match(/\s+|\S+/g) ?? [];
const plain = ({ runs }: Paragraph) => runs.map((run) => run.text).join('');

/** From and to, in letters, of every piece that the other text does not have. */
function changed(all: string[], kept: Set<number>): [number, number][] {
  const out: [number, number][] = [];
  let letter = 0;
  all.forEach((piece, n) => {
    // A space between two changed words belongs to them, so that the line below them is whole.
    const between = !piece.trim() && n > 0 && n < all.length - 1;
    const is = between ? !kept.has(n - 1) && !kept.has(n + 1) : !kept.has(n);
    const last = out.at(-1);
    if (is && last?.[1] === letter) last[1] += piece.length;
    else if (is) out.push([letter, letter + piece.length]);
    letter += piece.length;
  });
  return out;
}

/** The same runs, cut where a change begins or ends. Bold and the like stay as they are. */
export function markRuns(runs: Run[], ranges: [number, number][], mark: Mark): MarkedRun[] {
  const out: MarkedRun[] = [];
  let begin = 0;
  for (const run of runs) {
    const end = begin + run.text.length;
    const cuts = new Set([begin, end]);
    for (const at of ranges.flat()) if (at > begin && at < end) cuts.add(at);
    const places = [...cuts].sort((a, b) => a - b);
    for (let n = 0; n < places.length - 1; n++) {
      const [from, to] = [places[n] as number, places[n + 1] as number];
      const text = run.text.slice(from - begin, to - begin);
      const is = ranges.some(([a, b]) => from >= a && to <= b);
      out.push(is ? { ...run, text, mark } : { ...run, text });
    }
    begin = end;
  }
  return out;
}

export type Side = {
  blocks: Block[];
  /** Which of them are not the same on the other side. */
  changed: boolean[];
  /** Those and their neighbours. The rest can be folded away. */
  near: boolean[];
  /** Changed as a whole, such as a table. Their words are not marked. */
  whole: Set<Block>;
};

const side = (blocks: Block[]): Side => ({
  blocks: [...blocks],
  changed: blocks.map(() => false),
  near: blocks.map(() => false),
  whole: new Set(),
});

const alike = (a: Block, b: Block) => {
  const [one, two] = [new Set(wordsIn(a).split(/\s+/)), new Set(wordsIn(b).split(/\s+/))];
  const both = [...one].filter((word) => two.has(word)).length;
  return both / Math.max(one.size, two.size) >= ALIKE;
};

function put(to: Side, at: number, mark: Mark, kept?: Set<number>) {
  const block = to.blocks[at] as Block;
  to.changed[at] = true;
  if (block.kind !== 'paragraph') return to.whole.add(block);
  const ranges = changed(pieces(plain(block)), kept ?? new Set());
  const marked = { ...block, runs: markRuns(block.runs, ranges, mark) };
  to.blocks[at] = marked;
  return undefined;
}

export function compare(old: Block[], next: Block[]): { before: Side; after: Side } {
  const [before, after] = [side(old), side(next)];
  const pairs = [...same(old.map(print), next.map(print)), [old.length, next.length] as const];
  let [i, j] = [0, 0];
  for (const [a, b] of pairs) {
    if (i < a || j < b) {
      for (let n = Math.max(0, i - 1); n <= Math.min(a, old.length - 1); n++) before.near[n] = true;
      for (let n = Math.max(0, j - 1); n <= Math.min(b, next.length - 1); n++) after.near[n] = true;
    }
    let from = i;
    for (let n = j; n < b; n++) {
      const now = next[n] as Block;
      let match = -1;
      for (let k = from; k < a && match < 0; k++) {
        const was = old[k] as Block;
        if (was.kind === 'paragraph' && now.kind === 'paragraph' && alike(was, now)) match = k;
      }
      if (match < 0) {
        put(after, n, 'new');
        continue;
      }
      for (let k = from; k < match; k++) put(before, k, 'gone');
      const [was, is] = [plain(old[match] as Paragraph), plain(now as Paragraph)];
      const kept = same(pieces(was), pieces(is));
      put(before, match, 'gone', new Set(kept.map(([one]) => one)));
      put(after, n, 'new', new Set(kept.map(([, two]) => two)));
      if (was === is) {
        // Only its look is different, such as one word that is bold now.
        before.whole.add(before.blocks[match] as Block);
        after.whole.add(after.blocks[n] as Block);
      }
      from = match + 1;
    }
    for (let k = from; k < a; k++) put(before, k, 'gone');
    [i, j] = [a + 1, b + 1];
  }
  return { before, after };
}

export type Fold = { from: number; to: number; hidden: boolean };
const WORTH = 3; // Fewer paragraphs than this are shown, as the line about them is no shorter.

/** Which stretches to show, and which to fold away because nothing changes there. */
export function folds(near: boolean[]): Fold[] {
  const out: Fold[] = [];
  near.forEach((shown, n) => {
    const last = out.at(-1);
    if (last && last.hidden === !shown) last.to = n + 1;
    else out.push({ from: n, to: n + 1, hidden: !shown });
  });
  return out.reduce<Fold[]>((all, one) => {
    const hidden = one.hidden && one.to - one.from >= WORTH;
    const last = all.at(-1);
    if (last && !last.hidden && !hidden) last.to = one.to;
    else all.push({ ...one, hidden });
    return all;
  }, []);
}
