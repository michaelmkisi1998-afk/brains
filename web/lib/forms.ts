import { api, ask } from './api';
import type { components } from './api-types';

type S = components['schemas'];
export type Instrument = S['InstrumentShown'];
export type InstrumentLine = S['InstrumentLine'];
export type FormKind = S['NewInstrument']['kind'];
export type Definition = S['FormDefinition'];
export type QuestionText = S['FormQuestionText'];
export type QuestionType = QuestionText['type'];
export type Rule = NonNullable<QuestionText['relevance']>;
export type Leaf = S['WhenAnswer'];
export type How = Leaf['is'];
export type Sum = NonNullable<QuestionText['calculation']>;
export type Limits = S['Limits'];
export type Titles = Record<string, string>;
export type FormCheck = S['FormCheck'];
export type Finding = S['Finding'];
export type Covered = S['Covered'];
export type Published = S['PublishedShown'];
/** The whole draft, as it is saved. */
export type FormText = S['DraftText'];

const FORMS = '/api/v1/projects/{project_id}/instruments';
const ONE = `${FORMS}/{instrument_id}` as const;
const NUMBER = `${ONE}/versions/{number}` as const;

export const formsKey = (project: string) => ['projects', project, 'forms'] as const;
export const formKey = (project: string, form: string) => [...formsKey(project), form] as const;

export const formPath = (project: string, form: string, more = '') =>
  `/projects/${project}/forms/${form}${more}`;

/** The client forgets that a pair in a calculation is a pair. The shape is the same. */
const shown = (got: Promise<unknown>) => got as Promise<Instrument>;

export function formsApi(project: string) {
  const path = { project_id: project };
  const at = (form: string) => ({ path: { ...path, instrument_id: form } });
  const once = (key: string) => ({ header: { 'Idempotency-Key': key } });
  const over = (version: number) => ({ header: { 'If-Match': version } });
  return {
    every: async () => (await ask(api.GET(FORMS, { params: { path } }))).items,
    make: (body: S['NewInstrument'], key: string) =>
      shown(ask(api.POST(FORMS, { params: { path, ...once(key) }, body }))),
    show: (form: string) => shown(ask(api.GET(ONE, { params: at(form), cache: 'no-store' }))),
    save: (form: string, body: FormText, version: number, leaving = false) =>
      shown(
        ask(
          api.PUT(`${ONE}/draft`, {
            params: { ...at(form), ...over(version) },
            body,
            // A browser finishes a small request even after the page is closed.
            keepalive: leaving && JSON.stringify(body).length < 15_000,
          }),
        ),
      ),
    startAgain: (form: string, key: string) =>
      shown(ask(api.POST(`${ONE}/draft`, { params: { ...at(form), ...once(key) } }))),
    check: (form: string) =>
      ask(api.GET(`${ONE}/draft/check`, { params: at(form), cache: 'no-store' })),
    published: (form: string, number: number) =>
      ask(
        api.GET(NUMBER, { params: { path: { ...at(form).path, number } } }),
      ) as Promise<unknown> as Promise<Published>,
    publish: (form: string, number: number, version: number) =>
      shown(
        ask(
          api.POST(`${NUMBER}/publish`, {
            params: { path: { ...at(form).path, number }, ...over(version) },
          }),
        ),
      ),
    putAway: (form: string) => shown(ask(api.POST(`${ONE}/archive`, { params: at(form) }))),
    bringBack: (form: string) => shown(ask(api.POST(`${ONE}/bring-back`, { params: at(form) }))),
  };
}

// The draft and the copy on this device

/** The draft in the shape that the saver works with. */
export type DraftGot = { row_version: number; updated_at: string; text: FormText };

export function draftOf({ title, draft }: Instrument): DraftGot | undefined {
  if (!draft) return undefined;
  const { row_version, updated_at, definition, serves } = draft;
  return { row_version, updated_at, text: { title, definition, serves } };
}

/** With sorted names, and without what is empty: the server leaves that out. */
function tidy(value: unknown): unknown {
  if (Array.isArray(value)) return value.map(tidy);
  if (typeof value !== 'object' || value === null) return value;
  const kept = Object.entries(value)
    .map(([name, one]) => [name, tidy(one)] as const)
    // In a rule, "no" is an answer to compare with.
    .filter(([name, one]) => !isNothing(one) || (name === 'value' && one === false))
    .sort(([a], [b]) => (a < b ? -1 : 1));
  return Object.fromEntries(kept);
}
const isNothing = (value: unknown) =>
  value === undefined ||
  value === null ||
  value === false ||
  (Array.isArray(value) && !value.length) ||
  (typeof value === 'object' && !Array.isArray(value) && !Object.keys(value).length);

export const print = (value: unknown) => JSON.stringify(tidy(value));
const whole = ({ title, definition, serves }: FormText) => {
  const sorted = Object.entries(serves).map(([key, ids]) => [key, [...ids].sort()]);
  return print([title.trim(), definition, Object.fromEntries(sorted)]);
};
export const sameForm = (one: FormText, other: FormText) =>
  one === other || whole(one) === whole(other);
