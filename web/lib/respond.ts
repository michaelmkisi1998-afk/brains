import type { Form, Json, Seen } from './form-rules';
import { look } from './form-rules';
import type { Definition, QuestionText } from './forms';

/** What was answered so far, and where the person is. */
export type Filled = {
  consent: boolean | null;
  answers: { [key: string]: Json };
  /** The question on screen, as look() names it. Nothing is the first one, END is after the last. */
  at?: string;
};
export const END = 'end';
export const NOTHING: Filled = { consent: null, answers: {} };

/** One question to ask. Inside a repeat group, also which of them it is about. */
export type Step = { path: string; question: QuestionText; group?: QuestionText; row?: number };

const IN_ROW = /^(.+)\[([0-9]+)\]\.(.+)$/;

/** Every question to ask now, in order. What is worked out is never asked. */
export function stepsOf(form: Definition, seen: Seen): Step[] {
  const top = new Map(form.sections.flatMap((s) => s.questions).map((q) => [q.key, q]));
  return seen.visible.flatMap((path): Step[] => {
    const [, key = path, row, child] = IN_ROW.exec(path) ?? [];
    const outer = top.get(key);
    const question = child ? outer?.questions?.find((q) => q.key === child) : outer;
    if (!question || question.type === 'calculated') return [];
    return [child ? { path, question, group: outer, row: Number(row) } : { path, question }];
  });
}

export const lookAtForm = (form: Definition, { answers, consent }: Filled, today: string): Seen =>
  look(form as unknown as Form, answers, consent, today);

export const faultsOf = (seen: Seen, { question, row }: Step): string[] =>
  seen.faults.filter((one) => one.key === question.key && one.row === row).map((one) => one.what);

const isRow = (value: Json | undefined): value is { [key: string]: Json } =>
  typeof value === 'object' && value !== null && !Array.isArray(value);
export const rowsOf = ({ answers }: Filled, key: string): Json[] => {
  const rows = answers[key];
  return Array.isArray(rows) ? rows : [];
};

export function answerTo(filled: Filled, { question, group, row }: Step): Json | undefined {
  if (!group || row === undefined) return filled.answers[question.key];
  const one = rowsOf(filled, group.key)[row];
  return isRow(one) ? one[question.key] : undefined;
}

const put = (answers: { [key: string]: Json }, key: string, value: Json | undefined) => {
  const { [key]: _, ...rest } = answers;
  return value === undefined ? rest : { ...rest, [key]: value };
};
export function answer(filled: Filled, step: Step, value: Json | undefined): Filled {
  const { question, group, row } = step;
  if (!group || row === undefined)
    return { ...filled, answers: put(filled.answers, question.key, value) };
  const rows = rowsOf(filled, group.key).map((one, n) =>
    n === row ? put(isRow(one) ? one : {}, question.key, value) : one,
  );
  return { ...filled, answers: put(filled.answers, group.key, rows) };
}

/** The date by the clock of whoever collects, as the rules want it. */
export function dateHere(now = new Date()): string {
  const two = (n: number) => String(n).padStart(2, '0');
  return `${now.getFullYear()}-${two(now.getMonth() + 1)}-${two(now.getDate())}`;
}
