import type { components } from '../../../web/lib/api-types';
import type { Json, Seen } from '../../../web/lib/form-rules';
import type { Definition } from '../../../web/lib/forms';
import {
  dateHere,
  type Filled,
  faultsOf,
  lookAtForm,
  type Step,
  stepsOf,
} from '../../../web/lib/respond';

export type Limits = components['schemas']['SendingLimits'];
export type { Definition, Filled, Json, Step };

const MEDIA = ['image', 'audio', 'file'];
const SHA = /^[0-9a-f]{64}$/;
/** The names, times and marks around the answers. */
const AROUND = 500;

export const utf8 = (text: string) => new TextEncoder().encode(text);

/** By the phone's own clock, with its distance from UTC, as the server asks. */
export function stamp(at: Date): string {
  const two = (n: number) => String(Math.trunc(Math.abs(n))).padStart(2, '0');
  const away = -at.getTimezoneOffset();
  const time = [at.getHours(), at.getMinutes(), at.getSeconds()].map(two).join(':');
  return `${dateHere(at)}T${time}${away < 0 ? '-' : '+'}${two(away / 60)}:${two(away % 60)}`;
}

/** Where the first fault is that the operator can put right, or nothing if the form is done. */
export function firstFault(form: Definition, filled: Filled, now: Date): Step | undefined {
  const seen = lookAtForm(form, filled, dateHere(now));
  return stepsOf(form, seen).find((step) => faultsOf(seen, step).length > 0);
}

/** The exact text of a record. It is written once, and only this text is ever sent. */
export function textOf(
  draft: { id: string; form: string; started_at: string },
  form: Definition,
  filled: Filled,
  now: Date,
  version: string,
): string {
  const { consent } = filled;
  return JSON.stringify({
    ...{ id: draft.id, form: draft.form, consent },
    // Nothing that was not asked, and nothing at all without a yes.
    answers: consent === false ? {} : lookAtForm(form, filled, dateHere(now)).values,
    ...{ started_at: draft.started_at, completed_at: stamp(now), app_version: version },
  });
}

/** Every file that the answers name, once for each question. */
export function filesIn(form: Definition, answers: { [key: string]: Json }): Set<string> {
  const found = new Set<string>();
  const note = (key: string, type: string, value: Json | undefined) => {
    if (MEDIA.includes(type) && typeof value === 'string' && SHA.test(value))
      found.add(`${key} ${value}`);
  };
  for (const question of form.sections.flatMap((section) => section.questions)) {
    const value = answers[question.key];
    note(question.key, question.type, value);
    if (question.type !== 'repeat_group' || !Array.isArray(value)) continue;
    for (const row of value)
      for (const child of question.questions ?? [])
        note(child.key, child.type, (row as { [key: string]: Json } | null)?.[child.key]);
  }
  return found;
}

/** What is too much for one record. The server would keep such a record only as a text. */
export type TooMuch = 'group_rows' | 'group_answers' | 'record_files' | 'record_bytes';
export function tooMuch(form: Definition, { values }: Seen, limits: Limits): TooMuch | undefined {
  let inGroups = 0;
  for (const { key, type, questions } of form.sections.flatMap((section) => section.questions)) {
    const rows = values[key];
    if (type !== 'repeat_group' || !Array.isArray(rows)) continue;
    if (rows.length > limits.group_rows) return 'group_rows';
    inGroups += rows.length * (questions?.length ?? 0);
  }
  if (inGroups > limits.group_answers) return 'group_answers';
  if (filesIn(form, values).size > limits.record_files) return 'record_files';
  if (utf8(JSON.stringify(values)).length + AROUND > limits.record_bytes) return 'record_bytes';
  return undefined;
}
