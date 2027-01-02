import { api, ask } from './api';
import type { components } from './api-types';
import { isDate } from './form-rules';
import { inWords, limitsInWords } from './form-words';
import type { Definition, QuestionText } from './forms';
import { numberFrom } from './plans';
import { words } from './words';

type S = components['schemas'];
export type Operator = S['OperatorShown'];
export type FormOfOperator = S['FormOfOperator'];
export type Phone = S['PhoneShown'];
export type JoinCode = S['JoinCode'];
export type RecordLine = S['RecordLine'];
export type FieldRecord = S['RecordShown'];
export type RecordState = RecordLine['state'];
export type RecordFault = S['Fault'];
export type Media = S['MediaShown'];
export type Identity = S['Identity'];
export type Decision = S['NewReview']['decision'];
export type CountLine = S['CountLine'];
export type Days = S['Days'];
export type AskRecords = S['AskRecords'];
export type RecordExport = S['RecordExportShown'];

const w = words.fieldwork;
export const RECORD_STATES = Object.keys(w.states) as RecordState[];

const PROJECT = '/api/v1/projects/{project_id}';
const OPERATORS = `${PROJECT}/operators` as const;
const OPERATOR = `${OPERATORS}/{operator_id}` as const;
const RECORDS = `${PROJECT}/records` as const;
const RECORD = `${RECORDS}/{record_id}` as const;
const EXPORTS = `${PROJECT}/record-exports` as const;
const EXPORT = `${EXPORTS}/{record_export_id}` as const;

/** What a decision or a new operator changes stands under these, so all of it is asked again. */
export const teamKey = (project: string) => ['projects', project, 'operators'] as const;
export const recordsKey = (project: string) => ['projects', project, 'records'] as const;
export const recordKey = (project: string, id: string) =>
  [...recordsKey(project), 'one', id] as const;
export const recordExportsKey = (project: string) =>
  ['projects', project, 'record-exports'] as const;

export const teamPath = (project: string, operator?: string) =>
  `/projects/${project}/fieldwork${operator ? `/operators/${operator}` : ''}`;
/** "waiting" is every record that a person must decide about, as the counts have it. */
export type StateFilter = RecordState | 'waiting';
type Filters = { form?: string; operator?: string; state?: StateFilter };
export const recordsPath = (project: string, filters: Filters = {}) => {
  const query = new URLSearchParams(Object.entries(filters).filter(([, one]) => one));
  return `/projects/${project}/fieldwork/records${query.size ? `?${query}` : ''}`;
};
export const recordPath = (project: string, id: string, more = '') =>
  `/projects/${project}/fieldwork/records/${id}${more}`;
export const recordExportsPath = (project: string) => `/projects/${project}/fieldwork/exports`;

export function fieldApi(project: string) {
  const path = { project_id: project };
  const who = (operator_id: string) => ({ path: { ...path, operator_id } });
  const one = (record_id: string) => ({ path: { ...path, record_id } });
  const made = (record_export_id: string) => ({ path: { ...path, record_export_id } });
  const once = (key: string) => ({ header: { 'Idempotency-Key': key } });
  return {
    team: async () => (await ask(api.GET(OPERATORS, { params: { path } }))).items,
    add: (name: string, key: string) =>
      ask(api.POST(OPERATORS, { params: { path, ...once(key) }, body: { name } })),
    operator: (id: string) => ask(api.GET(OPERATOR, { params: who(id) })),
    rename: (id: string, name: string) =>
      ask(api.PUT(OPERATOR, { params: who(id), body: { name } })),
    makeCode: (id: string) => ask(api.POST(`${OPERATOR}/code`, { params: who(id) })),
    standDown: (id: string) => ask(api.POST(`${OPERATOR}/stand-down`, { params: who(id) })),
    bringBack: (id: string) => ask(api.POST(`${OPERATOR}/bring-back`, { params: who(id) })),
    phones: async (id: string) =>
      (await ask(api.GET(`${OPERATOR}/phones`, { params: who(id) }))).items,
    cutOff: (id: string, phone_id: string) =>
      ask(
        api.POST(`${OPERATOR}/phones/{phone_id}/cut-off`, {
          params: { path: { ...who(id).path, phone_id } },
        }),
      ),
    give: (id: string, body: S['GiveForm']) =>
      ask(api.POST(`${OPERATOR}/forms`, { params: who(id), body })),
    takeBack: (id: string, instrument_id: string) =>
      ask(
        api.POST(`${OPERATOR}/forms/{instrument_id}/take-back`, {
          params: { path: { ...who(id).path, instrument_id } },
        }),
      ),
    records: (query: Filters & { cursor?: string }) =>
      ask(api.GET(RECORDS, { params: { path, query } })),
    counts: async () => (await ask(api.GET(`${RECORDS}/counts`, { params: { path } }))).items,
    days: (query: { form?: string; days: number }) =>
      ask(api.GET(`${RECORDS}/days`, { params: { path, query } })),
    record: (id: string) => ask(api.GET(RECORD, { params: one(id) })),
    /** Written down each time. The answer must never be put in the page's memory for queries. */
    identity: (id: string) => ask(api.POST(`${RECORD}/identity`, { params: one(id) })),
    review: (id: string, body: S['NewReview']) =>
      ask(api.POST(`${RECORD}/review`, { params: one(id), body })),
    choose: (id: string, body: S['ChosenCopy']) =>
      ask(api.POST(`${RECORD}/choose`, { params: one(id), body })),
    downloadMedia: async (id: string, media_id: string) => {
      const params = { path: { ...one(id).path, media_id } };
      window.location.assign(
        (await ask(api.GET(`${RECORD}/media/{media_id}/download`, { params }))).url,
      );
    },
    exports: async () => (await ask(api.GET(EXPORTS, { params: { path } }))).items,
    makeExport: (body: AskRecords, key: string) =>
      ask(api.POST(EXPORTS, { params: { path, ...once(key) }, body })),
    export: (id: string) => ask(api.GET(EXPORT, { params: made(id) })),
    downloadExport: async (id: string) =>
      window.location.assign((await ask(api.GET(`${EXPORT}/download`, { params: made(id) }))).url),
  };
}

// Words

const dayOnly = new Intl.DateTimeFormat('en-GB', { dateStyle: 'medium', timeZone: 'UTC' });
/** A day without a time. It is the same day wherever the reader is. */
export const showDay = (day: string) => dayOnly.format(new Date(`${day}T00:00:00Z`));

/** What people call a record: its study number, or else the end of its ID. */
export const recordName = ({ id, record_number }: Pick<RecordLine, 'id' | 'record_number'>) =>
  record_number ? w.records.study(record_number) : w.records.unnamed(id.slice(-6).toUpperCase());

const SPOKEN: Record<string, string> = Object.fromEntries(
  'Alfa Bravo Charlie Delta Echo Foxtrot Golf Hotel India Juliett Kilo Lima Mike November Oscar Papa Quebec Romeo Sierra Tango Uniform Victor Whiskey X-ray Yankee Zulu'
    .split(' ')
    .map((word) => [word[0], word]),
);
const NUMBERS = 'zero one two three four five six seven eight nine'.split(' ');
/** "A7" as "Alfa", "seven", so that nobody mishears a letter on a bad line. */
export const spoken = (code: string) =>
  [...code]
    .filter((sign) => /[A-Z0-9]/.test(sign))
    .map((sign) => SPOKEN[sign] ?? NUMBERS[Number(sign)] ?? sign);

// The answers of a record, in the order of its own form

type Answers = { [key: string]: unknown };
export type Names = ReadonlyMap<string, unknown>;
export const namesOf = (identity: Identity): Names =>
  new Map(identity.answers.map((one) => [one.question_key, one.value]));

export type Line = {
  key: string;
  label: string;
  /** Empty if there is no answer, or if it is hidden. */
  text: string;
  /** Locked away, and not opened. Nobody can say here whether there is an answer. */
  hidden: boolean;
  /** Only for a repeat group: the lines of each one in it. */
  rows?: Line[][];
  /** The answer as it was sent, to compare it with another copy. */
  raw: unknown;
};

const isObject = (value: unknown): value is Answers =>
  typeof value === 'object' && value !== null && !Array.isArray(value);
export const firstLanguage = ({ languages }: Definition) => languages[0] ?? 'en';
export const questionsOf = ({ sections }: Definition) =>
  sections.flatMap(({ questions }) => questions.flatMap((q) => [q, ...(q.questions ?? [])]));
const labelOf = (question: QuestionText, language: string) =>
  inWords(question.label, language) || question.key;

/** An answer as people read it. One that does not fit its question is shown as it was sent. */
export function answerText(question: QuestionText, value: unknown, language: string): string {
  if (value === undefined || value === null) return '';
  const { type } = question;
  const chosen = (one: unknown) => {
    const option = question.options?.find((o) => o.value === one);
    return option ? inWords(option.label, language) || option.value : String(one);
  };
  if (typeof value === 'boolean') {
    const [yes, no] = type === 'consent' ? w.record.agreed : w.record.yesNo;
    return value ? yes : no;
  }
  if (typeof value === 'string') {
    if (type === 'date' && isDate(value)) return showDay(value);
    if (type === 'single_select') return chosen(value);
    const file = w.record.file[type];
    return file && /^[0-9a-f]{64}$/.test(value) ? w.record.seeFiles(file) : value;
  }
  if (type === 'multiple_select' && Array.isArray(value)) return value.map(chosen).join(', ');
  if (type === 'location' && isObject(value)) {
    const { lat, lon, within } = value;
    if (typeof lat === 'number' && typeof lon === 'number') {
      return w.record.place(lat, lon) + (typeof within === 'number' ? w.record.within(within) : '');
    }
  }
  return typeof value === 'number' ? String(value) : JSON.stringify(value);
}

/** Inside a repeat group the names come as a list of [row, answer]. */
const inRow = (value: unknown, row: number) =>
  Array.isArray(value) ? value.find((one) => Array.isArray(one) && one[0] === row)?.[1] : undefined;

/**
 * Every question of the form with its answer. Without `names`, what is identifying is hidden.
 * `closed` are questions that only another version of the form marks so, for the owner's look.
 */
export function linesOf(
  definition: Definition,
  answers: Answers,
  names?: Names,
  closed: string[] = [],
): Line[] {
  const language = firstLanguage(definition);
  const line = (question: QuestionText, given: unknown, opened: unknown): Line => {
    const hidden = (!!question.identifier && !names) || closed.includes(question.key);
    const raw = question.identifier ? opened : given;
    const text = answerText(question, raw, language);
    return { key: question.key, label: labelOf(question, language), text, hidden, raw };
  };
  return definition.sections.flatMap(({ questions }) =>
    questions.map((question) => {
      const given = answers[question.key];
      const made = line(question, given, names?.get(question.key));
      if (question.type !== 'repeat_group' || !Array.isArray(given)) return made;
      const rows = given.map((row, n) =>
        isObject(row)
          ? (question.questions ?? []).map((child) =>
              line(child, row[child.key], inRow(names?.get(child.key), n)),
            )
          : [{ ...made, text: JSON.stringify(row), raw: row }],
      );
      return { ...made, text: '', rows, raw: rows.map((row) => row.map((one) => one.raw ?? null)) };
    }),
  );
}

/** The same whatever the order of the names inside. */
const print = (value: unknown): string =>
  JSON.stringify(value, (_, one) =>
    isObject(one)
      ? Object.fromEntries(Object.entries(one).sort(([a], [b]) => (a < b ? -1 : 1)))
      : one,
  ) ?? '';
export type Pair = { key: string; label: string; left?: Line; right?: Line; differs: boolean };
/** Two copies beside each other. A question that only one form has stands after the others. */
export function pairs(left: Line[], right: Line[]): Pair[] {
  const others = new Map(right.map((one) => [one.key, one]));
  const own = new Set(left.map((one) => one.key));
  const pair = (l: Line | undefined, r: Line | undefined): Pair => {
    const { key, label } = (l ?? r) as Line;
    return {
      key,
      label,
      left: l,
      right: r,
      differs: print(l?.raw ?? null) !== print(r?.raw ?? null),
    };
  };
  return [
    ...left.map((one) => pair(one, others.get(one.key))),
    ...right.filter((one) => !own.has(one.key)).map((one) => pair(undefined, one)),
  ];
}
export const hasHidden = (lines: Line[]): boolean =>
  lines.some((one) => one.hidden || one.rows?.some(hasHidden));

/** A fault in plain words: what it is about, and what is wrong. */
export function faultText({ key, what, row }: RecordFault, definition: Definition) {
  const question = questionsOf(definition).find((one) => one.key === key);
  if (!key) return { about: w.record.whole, says: w.record.all[what] ?? w.record.otherFault(what) };
  const name = question ? labelOf(question, firstLanguage(definition)) : key;
  const allowed = question && limitsInWords(question.type, question.constraints);
  const limited = !['required', 'type', 'letter', 'choice'].includes(what) && allowed;
  const says = w.record.what[what] ?? w.record.otherFault(what);
  return {
    about: typeof row === 'number' ? `${name} (${w.record.row(row + 1)})` : name,
    says: limited ? `${says} ${w.record.limits(allowed)}` : says,
  };
}
/** After these, the text as it was sent is kept too. */
export const KEEPS_ALL = new Set(['unknown', 'letter', 'left_out', 'time', 'too_big']);

// Numbers

/** The counts of every operator together, for each form. */
export function byForm(lines: CountLine[]): CountLine[] {
  const found = new Map<string, CountLine>();
  for (const one of lines) {
    const before = found.get(one.instrument_id);
    const last = [one.last_received_at, before?.last_received_at ?? ''].sort()[1] as string;
    found.set(one.instrument_id, {
      ...one,
      received: one.received + (before?.received ?? 0),
      refused_consent: one.refused_consent + (before?.refused_consent ?? 0),
      waiting: one.waiting + (before?.waiting ?? 0),
      set_aside: one.set_aside + (before?.set_aside ?? 0),
      last_received_at: last,
    });
  }
  return [...found.values()];
}

/** The top of a scale that is easy to read and has a whole number in its middle. */
export function topOf(most: number): number {
  for (let step = 1; ; step *= 10) {
    const top = [2, 4, 6, 10].map((one) => one * step).find((one) => one >= most);
    if (top) return top;
  }
}

/** "200" and "1,000". Nothing for an empty field, NaN for what is no target. */
export function targetFrom(typed: string): number | undefined {
  const text = typed.replace(/\s/g, '');
  if (!text) return undefined;
  const n = numberFrom(text);
  return Number.isInteger(n) && n >= 1 && n <= 1_000_000 ? n : Number.NaN;
}
