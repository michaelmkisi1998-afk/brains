/**
 * What a filled-in form means: which questions are asked, what is worked out, and what is wrong.
 *
 * The server gives the same answers, from api/modules/instruments/form_rules.py. Both must pass
 * every case in form-cases.json, so a change here is a change there and a new case.
 *
 * A question may look only at what stands before it, so one pass from top to bottom is enough.
 */

export type Json = null | boolean | number | string | Json[] | { [key: string]: Json };
type Answers = { [key: string]: Json };
export type Rule =
  | { all: Rule[] }
  | { any: Rule[] }
  | { not: Rule }
  | { question: string; is: string; value?: string | number | boolean };
export type Sum = { [how: string]: Json };
export type Question = {
  key: string;
  type: string;
  required?: boolean;
  constraints?: { [name: string]: string | number | boolean | null } | null;
  relevance?: Rule | null;
  calculation?: Sum | null;
  options?: { value: string }[];
  questions?: Question[];
};
export type Form = {
  requires_consent?: boolean;
  sections: { relevance?: Rule | null; questions: Question[] }[];
};
export type Fault = { key: string; what: string; row?: number };
export type Seen = {
  /** The questions to ask, such as "age", or "children[0].age" inside a group. */
  visible: string[];
  /** What is kept: nothing that was not asked, and every answer that was worked out. */
  values: Answers;
  /** An answer with a fault is kept too. Nobody throws away what a person said. */
  faults: Fault[];
};

/** Named, because each language has its own idea of what an empty letter is. */
const BLANK = /^[ \t\n\r\u00a0]*$/;
const FORMATS: { [name: string]: RegExp } = {
  digits: /^[0-9]+$/,
  letters_digits: /^[A-Za-z0-9]+$/,
  phone: /^\+?[0-9]{9,15}$/,
};
const MEDIA = ['image', 'audio', 'file'];
const TEXTS = ['short_text', 'long_text'];
const DATE = /^([0-9]{4})-([0-9]{2})-([0-9]{2})$/;
const TIME = /^([01][0-9]|2[0-3]):[0-5][0-9]$/;
const SHA = /^[0-9a-f]{64}$/;

/** Where an answer goes that is kept, and what the questions after it can see. */
type Place = { seen: Map<string, Json>; kept: Answers; where: string; row?: number };

/** `today` is a date by the clock of whoever collects. */
export function look(form: Form, answers: Json, consent: boolean | null, today: string): Seen {
  const out: Seen = { visible: [], values: {}, faults: [] };
  if (form.requires_consent && consent !== true) {
    if (consent === null) out.faults.push({ key: '', what: 'consent' });
    return out; // Without a yes, no answer is kept.
  }
  const given = isObject(answers) ? answers : {};
  const place: Place = { seen: new Map(), kept: out.values, where: '' };
  const known = new Set<string>();
  for (const section of form.sections) {
    const shown = holds(section.relevance, place.seen);
    for (const question of section.questions) {
      known.add(question.key);
      if (shown && holds(question.relevance, place.seen)) one(question, given, place, out, today);
    }
  }
  for (const key of Object.keys(given)) {
    if (!known.has(key)) out.faults.push({ key, what: 'unknown' });
  }
  return out;
}

function one(question: Question, given: Answers, place: Place, out: Seen, today: string): void {
  const { key, type } = question;
  const { seen, kept, where, row } = place;
  out.visible.push(where + key);
  const fault = (what: string) => {
    out.faults.push(row === undefined ? { key, what } : { key, what, row });
  };
  if (type === 'calculated') {
    const value = question.calculation ? workedOut(question.calculation, seen, today) : null;
    if (typeof value !== 'number') {
      if (question.required) fault('required');
      return;
    }
    kept[key] = value + 0; // No phone may say -0.
    seen.set(key, value + 0);
    return;
  }
  const value: Json = (Object.hasOwn(given, key) ? given[key] : null) ?? null;
  if (isEmpty(value)) {
    if (question.required) fault('required');
    // "At least one" is not met by none.
    else if (type === 'repeat_group')
      size(question, 0, ['too_few', 'too_many'], ['min', 'max'], fault);
    if (type === 'repeat_group') seen.set(key, []);
    return;
  }
  if (type === 'repeat_group') {
    if (!Array.isArray(value)) {
      kept[key] = value;
      seen.set(key, []);
      fault('type');
      return;
    }
    const [rows, counted] = everyRow(question, value, seen, out, today);
    kept[key] = rows;
    seen.set(key, counted);
    size(question, value.length, ['too_few', 'too_many'], ['min', 'max'], fault);
    return;
  }
  if (!isA(type, value)) {
    kept[key] = value; // Kept, but no rule can count on it.
    fault('type');
    return;
  }
  const clean = typeof value === 'number' ? value + 0 : value;
  kept[key] = clean;
  seen.set(key, clean);
  wrong(question, clean, today, fault);
}

/** The rows as they are kept, and as a total sees them: there, what was not asked counts as 0. */
function everyRow(
  group: Question,
  rows: Json[],
  seen: Map<string, Json>,
  out: Seen,
  today: string,
): [Json[], Json[]] {
  const kept: Json[] = [];
  const counted: Json[] = [];
  const children = group.questions ?? [];
  rows.forEach((row, n) => {
    if (!isObject(row)) {
      kept.push(row);
      counted.push({});
      out.faults.push({ key: group.key, what: 'type', row: n });
      return;
    }
    const mine: Answers = {};
    const skipped: Answers = {};
    const place = { seen: new Map(seen), kept: mine, where: `${group.key}[${n}].`, row: n };
    for (const question of children) {
      if (holds(question.relevance, place.seen)) one(question, row, place, out, today);
      else skipped[question.key] = 0;
    }
    for (const key of Object.keys(row)) {
      if (!children.some((q) => q.key === key)) out.faults.push({ key, what: 'unknown', row: n });
    }
    kept.push(mine);
    counted.push({ ...mine, ...skipped });
  });
  return [kept, counted];
}

// One answer

function isObject(value: Json | undefined): value is Answers {
  return typeof value === 'object' && value !== null && !Array.isArray(value);
}

function isEmpty(value: Json): boolean {
  if (typeof value === 'string') return BLANK.test(value);
  return value === null || (Array.isArray(value) && value.length === 0);
}

function isNumber(value: Json | undefined): value is number {
  return typeof value === 'number' && Math.abs(value) <= Number.MAX_SAFE_INTEGER;
}

function isA(type: string, value: Json): boolean {
  if (type === 'integer' || type === 'rating') return isNumber(value) && Number.isInteger(value);
  if (type === 'decimal') return isNumber(value);
  if (type === 'yes_no' || type === 'consent') return typeof value === 'boolean';
  if (type === 'multiple_select') {
    return Array.isArray(value) && value.every((v) => typeof v === 'string');
  }
  if (type === 'location') return isPlace(value);
  if (typeof value !== 'string') return false;
  if (type === 'date') return isDate(value);
  if (type === 'time') return TIME.test(value);
  if (MEDIA.includes(type)) return SHA.test(value);
  return TEXTS.includes(type) || type === 'single_select';
}

function isPlace(value: Json): boolean {
  if (!isObject(value)) return false;
  const { lat, lon, within = 0, ...more } = value;
  if (Object.keys(more).length > 0) return false;
  if (!isNumber(lat) || !isNumber(lon) || !isNumber(within)) return false;
  return Math.abs(lat) <= 90 && Math.abs(lon) <= 180 && within >= 0;
}

export function isDate(value: string): boolean {
  const found = DATE.exec(value);
  if (!found) return false;
  const [year, month, day] = found.slice(1).map(Number) as [number, number, number];
  if (year < 1 || month < 1 || month > 12) return false;
  const leap = year % 4 === 0 && (year % 100 !== 0 || year % 400 === 0);
  const days = [31, leap ? 29 : 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31];
  return day >= 1 && day <= (days[month - 1] as number);
}

function wrong(question: Question, value: Json, today: string, say: (what: string) => void): void {
  const { type } = question;
  const limits = question.constraints ?? {};
  if (['integer', 'decimal', 'rating', 'date', 'time'].includes(type)) {
    if (isSet(limits.min) && (value as string) < (limits.min as string)) say('min');
    if (isSet(limits.max) && (value as string) > (limits.max as string)) say('max');
    if (type === 'date' && limits.not_future && (value as string) > today) say('future');
  } else if (TEXTS.includes(type)) {
    const text = value as string;
    // Whole letters, as the server counts them. "length" counts some of them twice.
    const letters = [...text].length;
    size(question, letters, ['too_short', 'too_long'], ['min_length', 'max_length'], say);
    if (limits.format && !FORMATS[limits.format as string]?.test(text)) say('format');
  } else if (type === 'single_select') {
    if (!question.options?.some((o) => o.value === value)) say('choice');
  } else if (type === 'multiple_select') {
    const chosen = value as string[];
    const all = new Set(question.options?.map((o) => o.value));
    if (new Set(chosen).size < chosen.length || !chosen.every((v) => all.has(v))) say('choice');
    size(question, chosen.length, ['too_few', 'too_many'], ['min', 'max'], say);
  }
}

function isSet(limit: Json | undefined): boolean {
  return limit !== null && limit !== undefined;
}

function size(
  question: Question,
  count: number,
  [few, many]: [string, string],
  [least, most]: [string, string],
  say: (what: string) => void,
): void {
  const limits = question.constraints ?? {};
  if (isSet(limits[least]) && count < (limits[least] as number)) say(few);
  if (isSet(limits[most]) && count > (limits[most] as number)) say(many);
}

// When a question is asked

/**
 * Of a question without an answer, only "not_answered" is true. So "is not male" is false for
 * someone who did not say.
 */
export function holds(rule: Rule | null | undefined, seen: Map<string, Json>): boolean {
  if (rule === null || rule === undefined) return true;
  if ('all' in rule) return rule.all.every((r) => holds(r, seen));
  if ('any' in rule) return rule.any.some((r) => holds(r, seen));
  if ('not' in rule) return !holds(rule.not, seen);
  const answer = seen.get(rule.question);
  const { is: how, value } = rule;
  if (answer === undefined || answer === null || (Array.isArray(answer) && answer.length === 0)) {
    return how === 'not_answered';
  }
  if (how === 'answered' || how === 'not_answered') return how === 'answered';
  if (how === 'includes') return Array.isArray(answer) && answer.includes(value as string);
  if (value === undefined || typeof answer !== typeof value || typeof answer === 'object') {
    return false;
  }
  if (typeof value === 'number' && !isNumber(value)) return false;
  if (how === 'equals') return answer === value;
  if (how === 'not_equals') return answer !== value;
  if (how === 'above') return answer > value;
  if (how === 'at_least') return answer >= value;
  if (how === 'below') return answer < value;
  return answer <= value;
}

// What is worked out

/** null as soon as something is missing. A total of what is there would be a wrong total. */
export function workedOut(
  sum: Sum,
  seen: Map<string, Json>,
  today: string,
): number | string | null {
  const [how, inside] = Object.entries(sum)[0] as [string, Json];
  if (how === 'number') return inside as number;
  if (how === 'today') return today;
  if (how === 'answer') {
    const value = seen.get(inside as string);
    return typeof value === 'string' || isNumber(value) ? value : null;
  }
  if (how === 'count_of' || how === 'sum_of') return overRows(how, inside, seen);
  const items = inside as Json[];
  if (how === 'round') {
    const value = workedOut(items[0] as Sum, seen, today);
    return typeof value === 'number' ? rounded(value, items[1] as number) : null;
  }
  const parts = items.map((item) => workedOut(item as Sum, seen, today));
  if (how === 'years_between') return years(parts[0], parts[1]);
  let total: number | null = null;
  for (const part of parts) {
    if (typeof part !== 'number') return null;
    if (total === null) total = part;
    else if (how === 'add') total += part;
    else if (how === 'subtract') total -= part;
    else if (how === 'multiply') total *= part;
    else if (part === 0) return null;
    else total /= part;
  }
  return isNumber(total) ? total : null;
}

function overRows(how: string, inside: Json, seen: Map<string, Json>): number | null {
  const [group, child] = Array.isArray(inside) ? (inside as string[]) : [inside as string];
  const rows = seen.get(group as string);
  if (!Array.isArray(rows)) return null;
  if (how === 'count_of') return rows.length;
  let total = 0;
  for (const row of rows) {
    const value = (row as Answers)[child as string];
    if (!isNumber(value)) return null;
    total += value;
  }
  return isNumber(total) ? total : null;
}

/** Halves go away from zero, as people learn it. Phones and Python round halves differently. */
function rounded(value: number, places: number): number | null {
  const big = Math.abs(value) * 10 ** places + 0.5;
  if (!Number.isFinite(big)) return null;
  const done = Math.floor(big) / 10 ** places;
  return value < 0 && done ? -done : done;
}

/** Whole years, such as an age. */
function years(first: Json | undefined, last: Json | undefined): number | null {
  if (typeof first !== 'string' || typeof last !== 'string') return null;
  if (!isDate(first) || !isDate(last) || last < first) return null;
  const early = last.slice(5) < first.slice(5) ? 1 : 0;
  return Number(last.slice(0, 4)) - Number(first.slice(0, 4)) - early;
}
