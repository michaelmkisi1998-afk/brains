'use client';

import { useId, useState } from 'react';
import { isDate, type Json } from '@/lib/form-rules';
import type { QuestionText } from '@/lib/forms';
import { numberFrom } from '@/lib/plans';
import type { Step } from '@/lib/respond';
import type { RespondentWords } from '@/words/respondent';

/** How a place, a photo, a sound or a file is taken. The phone does it, and a preview pretends. */
export type Capture = (kind: 'location' | 'image' | 'audio' | 'file') => Promise<Json>;

type Asked = {
  id: string;
  question: QuestionText;
  w: RespondentWords;
  language: string;
  value: Json | undefined;
  put: (value: Json | undefined) => void;
  about: { 'aria-describedby'?: string; 'aria-invalid'?: true };
  capture: Capture;
};

const ONE_FIELD = ['short_text', 'long_text', 'integer', 'decimal', 'date', 'time'];
/** A longer scale is easier to type than to choose from. */
const LONGEST_SCALE = 11;

function scaleOf({ type, constraints }: QuestionText): number[] {
  const { min, max } = constraints ?? {};
  if (type !== 'rating' || typeof min !== 'number' || typeof max !== 'number') return [];
  const count = max - min + 1;
  return count > 0 && count <= LONGEST_SCALE
    ? Array.from({ length: count }, (_, n) => min + n)
    : [];
}

/** One question with its hint, its field and what is wrong with the answer. */
export function Question({
  step: { question, group, row },
  faults,
  ...asked
}: Omit<Asked, 'id' | 'question' | 'about'> & { step: Step; faults: string[] }) {
  const id = useId();
  const { w, language, value, put } = asked;
  const label = question.label[language] || question.key;
  const hint = question.hint?.[language];
  const limits = limitsOf(question, w, language);
  const typed = ONE_FIELD.includes(question.type) || (isRating(question) && !scaleOf(question)[0]);
  const notes = (
    <span id={`${id}h`} className="mt-1 block font-normal text-ink-soft">
      {[
        hint,
        limits,
        question.type === 'multiple_select' && w.many,
        !question.required && w.optional,
      ]
        .filter(Boolean)
        .map((line) => (
          <span key={String(line)} className="block whitespace-pre-line">
            {line}
          </span>
        ))}
    </span>
  );
  const about: Asked['about'] = {
    'aria-describedby': faults.length ? `${id}h ${id}e` : `${id}h`,
    ...(faults.length ? { 'aria-invalid': true } : {}),
  };
  const body = <Answer {...asked} id={id} question={question} about={about} />;
  const more = value !== undefined && !question.required && !typed && (
    <button type="button" className="mt-3" onClick={() => put(undefined)}>
      {w.clear}
    </button>
  );
  return (
    <>
      {group && row !== undefined && (
        <p className="mb-1 text-ink-soft">{w.which(group.label[language] || group.key, row + 1)}</p>
      )}
      {typed ? (
        <>
          <label htmlFor={id} className="block whitespace-pre-line font-semibold">
            {label}
          </label>
          {notes}
          <div className="mt-3">{body}</div>
        </>
      ) : (
        <fieldset className="min-w-0" aria-describedby={about['aria-describedby']}>
          <legend className="whitespace-pre-line font-semibold">{label}</legend>
          {notes}
          <div className="mt-3 grid gap-2">{body}</div>
          {question.type !== 'repeat_group' && more}
        </fieldset>
      )}
      {faults.length > 0 && (
        <p id={`${id}e`} role="alert" data-wrong className="mt-3 font-semibold">
          {wordsFor(question, faults[0] as string, w)}
        </p>
      )}
    </>
  );
}

const isRating = ({ type }: QuestionText) => type === 'rating';

function Answer({ id, question, w, language, value, put, about, capture }: Asked) {
  const { type } = question;
  const scale = scaleOf(question);
  const [busy, setBusy] = useState(false);
  if (type === 'multiple_select') {
    const chosen = Array.isArray(value) ? value : [];
    return (question.options ?? []).map((one) => (
      <label key={one.value} data-choice>
        <input
          type="checkbox"
          checked={chosen.includes(one.value)}
          onChange={(e) => {
            const next = e.target.checked
              ? [...chosen, one.value]
              : chosen.filter((v) => v !== one.value);
            put(next.length ? next : undefined);
          }}
        />
        {one.label[language] || one.value}
      </label>
    ));
  }
  const choices: [Json, string][] =
    type === 'single_select'
      ? (question.options ?? []).map((one) => [one.value, one.label[language] || one.value])
      : type === 'yes_no'
        ? [
            [true, w.yes],
            [false, w.no],
          ]
        : type === 'consent'
          ? [
              [true, w.agree],
              [false, w.disagree],
            ]
          : scale.map((n) => [n, String(n)]);
  if (choices.length || type === 'single_select') {
    return choices.map(([one, label]) => (
      <label key={String(one)} data-choice>
        <input type="radio" name={id} checked={value === one} onChange={() => put(one)} />
        {label}
      </label>
    ));
  }
  if (type === 'repeat_group') {
    const rows = Array.isArray(value) ? value : [];
    return (
      <>
        <p role="status">{w.rows(rows.length)}</p>
        {rows.map((_, n) => (
          // biome-ignore lint/suspicious/noArrayIndexKey: a row has no other name than its number.
          <button key={n} type="button" onClick={() => put(rows.filter((_, m) => m !== n))}>
            {w.remove(n + 1)}
          </button>
        ))}
        <button type="button" onClick={() => put([...rows, {}])}>
          {w.add}
        </button>
      </>
    );
  }
  if (type === 'location' || type === 'image' || type === 'audio' || type === 'file') {
    return (
      <>
        {value !== undefined && <p role="status">{w.captured}</p>}
        <button
          type="button"
          disabled={busy}
          onClick={async () => {
            setBusy(true);
            put(await capture(type));
            setBusy(false);
          }}
        >
          {w.capture[type]}
        </button>
      </>
    );
  }
  const text = typeof value === 'string' ? value : '';
  const put_ = (typed: string) => put(typed || undefined);
  if (type === 'long_text')
    return (
      <textarea {...about} id={id} rows={4} value={text} onChange={(e) => put_(e.target.value)} />
    );
  if (type === 'integer' || type === 'decimal' || type === 'rating')
    return <NumberTyped {...about} id={id} whole={type !== 'decimal'} value={value} put={put} />;
  return (
    <input
      {...about}
      id={id}
      type={type === 'date' || type === 'time' ? type : 'text'}
      autoComplete="off"
      value={text}
      onChange={(e) => put_(e.target.value)}
    />
  );
}

/** Keeps what was typed. "2,5" is a number too, and "about 5" stays as it is until it is put right. */
function NumberTyped({
  whole,
  value,
  put,
  ...input
}: {
  id: string;
  whole: boolean;
  value: Json | undefined;
  put: (value: Json | undefined) => void;
}) {
  const [typed, setTyped] = useState(value === undefined ? '' : String(value));
  return (
    <input
      {...input}
      type="text"
      inputMode={whole ? 'numeric' : 'decimal'}
      autoComplete="off"
      value={typed}
      onChange={(e) => {
        const text = e.target.value;
        setTyped(text);
        const n = numberFrom(text);
        put(text.trim() ? (Number.isFinite(n) ? n : text) : undefined);
      }}
    />
  );
}

/** The limits of a number, a date or a time in words, so that nobody has to guess them. */
function limitsOf(
  { type, constraints }: QuestionText,
  w: RespondentWords,
  language: string,
): string | undefined {
  const { min, max } = constraints ?? {};
  if (!['integer', 'decimal', 'date', 'time'].includes(type)) return undefined;
  // A day without a time, so no time zone may move it to the day before.
  const day = new Intl.DateTimeFormat([language === 'en' ? 'en-GB' : language, 'en-GB'], {
    dateStyle: 'long',
    timeZone: 'UTC',
  });
  const show = (limit: string | number) =>
    type === 'date' && typeof limit === 'string' && isDate(limit)
      ? day.format(new Date(limit))
      : String(limit);
  const says = type === 'date' || type === 'time' ? w.dates : w.range;
  const [low, high] = [min ?? undefined, max ?? undefined];
  if (low !== undefined && high !== undefined) return says.both(show(low), show(high));
  if (low !== undefined) return says.min(show(low));
  return high === undefined ? undefined : says.max(show(high));
}

function wordsFor({ type, constraints }: QuestionText, fault: string, w: RespondentWords): string {
  const says: Record<string, string> = w.faults;
  const day = type === 'date' || type === 'time';
  if (fault === 'type' && type === 'decimal') return w.faults.number;
  if (fault === 'type' && (type === 'integer' || type === 'rating')) return w.faults.whole;
  if (fault === 'format') return says[constraints?.format ?? ''] ?? w.faults.type;
  if (day && fault === 'min') return w.faults.early;
  if (day && fault === 'max') return w.faults.late;
  return says[fault] ?? w.faults.type;
}
