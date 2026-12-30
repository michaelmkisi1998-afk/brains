import type { components } from './api-types';
import { served } from './look';

type S = components['schemas'];
export type Run = S['Run'];
export type Cite = S['Cite'];
export type Cell = S['Cell'];
export type Paragraph = S['Paragraph'];
export type Table = S['Table'];
export type Figure = S['SavedFigure'];
export type Contents = S['Contents'];
export type Block = Paragraph | Table | Figure | Contents;
/** What a researcher can change in one section. */
export type Text = S['SectionText'];

type Bag = Record<string, unknown>;

/** What the API fills in when a field is left out. Two texts are the same if only these differ. */
const LEFT_OUT: Bag = {
  page: null,
  sideways: false,
  marker: null,
  caption: null,
  layout: 'normal',
  across: 1,
  down: 1,
  unsure: false,
  bold: false,
  italic: false,
  underline: false,
  raised: false,
  lowered: false,
  header_rows: 1,
  cite: null,
  narrative: false,
  locator: '',
};

/** The same value without the fields that hold what the API would fill in, keys in order. */
export function slim(value: unknown): unknown {
  if (Array.isArray(value)) return value.map(slim);
  if (value === null || typeof value !== 'object') return value;
  const kept = Object.entries(value).filter(
    ([key, v]) => v !== undefined && !(key in LEFT_OUT && LEFT_OUT[key] === v),
  );
  return Object.fromEntries(
    kept.sort(([a], [b]) => (a < b ? -1 : 1)).map(([key, v]) => [key, slim(v)]),
  );
}

export const print = (value: unknown) => JSON.stringify(slim(value));
export const sameBlock = (a: Block, b: Block) => a === b || print(a) === print(b);

export function sameText(a: Text, b: Text): boolean {
  if (a === b) return true;
  if (a.level !== b.level || a.heading.trim() !== b.heading.trim()) return false;
  return a.blocks === b.blocks || print(a.blocks) === print(b.blocks);
}

export const textOf = ({ heading, level, blocks }: Text): Text => ({ heading, level, blocks });

export const wordsIn = (block: Block) =>
  block.kind === 'paragraph'
    ? [block.marker, block.runs.map((r) => r.text).join('')].filter(Boolean).join(' ').trim()
    : '';

/** The API turns only a short paragraph with words into a heading. */
export const canBeHeading = (block: Block) => {
  const { length } = wordsIn(block);
  return length > 0 && length <= 500;
};

export const pictureAt = (project: string, picture: string) =>
  served(`/api/v1/projects/${project}/pictures/${picture}`);
