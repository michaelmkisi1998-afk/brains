'use client';

import { type FormEvent, useState } from 'react';
import { Button } from '@/components/button';
import { Choice, Field } from '@/components/form';
import type { Refusal } from '@/lib/api';
import type { components } from '@/lib/api-types';
import { type Mark, nameOf, type Rule, type RuleKind, unitOf } from '@/lib/rules';
import { words } from '@/lib/words';

const w = words.rules;
type NewOwn = components['schemas']['NewOwnRule'];

/** "2,5" and "2.5" are both how people type it. */
const numberFrom = (text: string) =>
  text.trim() ? Number(text.trim().replace(',', '.')) : Number.NaN;

/** The researcher's own value for one rule. The server decides whether it makes sense. */
export function OwnRule({
  name: key,
  rule,
  kind,
  save,
  close,
}: {
  name: string;
  rule?: Rule;
  kind: RuleKind;
  save: (body: NewOwn) => Promise<Refusal | undefined>;
  close: () => void;
}) {
  const choices = w.choices[key];
  const sheet = key === 'mark_sheet';
  const [text, setText] = useState(sheet || rule?.value === undefined ? '' : String(rule.value));
  const [marks, setMarks] = useState<Mark[]>(
    sheet && Array.isArray(rule?.value) ? rule.value : [{ part: '', marks: 0 }],
  );
  const [why, setWhy] = useState(rule?.source === 'own' ? (rule.reason ?? '') : '');
  const [scope, setScope] = useState<'kind' | 'all'>('kind');
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);

  function read(): unknown {
    if (sheet) {
      const whole = marks.every((m) => m.part.trim() && Number.isInteger(m.marks) && m.marks > 0);
      return whole ? marks.map((m) => ({ ...m, part: m.part.trim() })) : undefined;
    }
    if (choices) return text === 'true' ? true : text === 'false' ? false : text || undefined;
    const number = numberFrom(text);
    return Number.isFinite(number) ? number : undefined;
  }
  async function send(event: FormEvent) {
    event.preventDefault();
    if (busy) return;
    const value = read();
    if (value === undefined) {
      return setError(sheet ? w.own.marks : choices ? w.own.missing : w.own.number);
    }
    setError('');
    setBusy(true);
    const refusal = await save({
      value,
      applies_to: scope === 'all' ? 'all' : kind,
      reason: why,
    });
    setBusy(false);
    if (refusal) setError(`${refusal.title}. ${refusal.detail.replace('Value error, ', '')}`);
    else close();
  }

  const id = `own-${key}`;
  const unit = unitOf(key);
  return (
    <form
      noValidate
      onSubmit={send}
      aria-label={`${w.own.set}: ${nameOf(key)}`}
      onKeyDown={(e) => e.key === 'Escape' && close()}
      className="mt-3 max-w-xl bg-panel p-4"
    >
      {sheet ? (
        <Marks marks={marks} change={setMarks} error={error} />
      ) : choices ? (
        <>
          <Choice
            id={id}
            label={<span className="font-semibold">{w.own.value}</span>}
            empty={rule ? undefined : w.own.choose}
            options={choices}
            value={text}
            autoFocus
            aria-describedby={error ? `${id}-error` : undefined}
            onChange={(e) => setText(e.target.value)}
          />
          {error && <Wrong id={`${id}-error`}>{error}</Wrong>}
        </>
      ) : (
        <Field
          id={id}
          label={w.own.value}
          plain={unit}
          inputMode="decimal"
          autoComplete="off"
          autoFocus
          value={text}
          error={error}
          onChange={(e) => {
            setText(e.target.value);
            setError('');
          }}
        />
      )}
      <Field
        id={`${id}-why`}
        label={w.own.why}
        plain={words.optional}
        hint={w.own.whyHint}
        maxLength={500}
        value={why}
        onChange={(e) => setWhy(e.target.value)}
      />
      <Choice
        id={`${id}-scope`}
        label={<span className="font-semibold">{w.own.scope}</span>}
        options={w.own.scopes}
        value={scope}
        onChange={(e) => setScope(e.target.value as 'kind' | 'all')}
      />
      <div className="flex flex-wrap gap-2">
        <Button type="submit" label={w.own.save} kind="quiet" busy={busy} />
        <Button label={w.own.cancel} kind="quiet" onClick={close} />
      </div>
    </form>
  );
}

const Wrong = ({ id, children }: { id: string; children: string }) => (
  <p id={id} role="alert" className="mb-4 text-small text-alert">
    <span aria-hidden="true">▲ </span>
    {children}
  </p>
);

function Marks({
  marks,
  change,
  error,
}: {
  marks: Mark[];
  change: (marks: Mark[]) => void;
  error: string;
}) {
  const put = (at: number, more: Partial<Mark>) =>
    change(marks.map((mark, n) => (n === at ? { ...mark, ...more } : mark)));
  const total = marks.reduce((sum, { marks: n }) => sum + (Number.isFinite(n) ? n : 0), 0);
  const box = 'min-h-12 min-w-0 border border-line bg-raised px-3 text-bone';
  return (
    <fieldset className="mb-4 min-w-0">
      <legend className="font-semibold">{nameOf('mark_sheet')}</legend>
      {marks.map(({ part, marks: n }, at) => (
        // biome-ignore lint/suspicious/noArrayIndexKey: a part has no name of its own until it is typed.
        <div key={at} className="mt-2 flex flex-wrap gap-2">
          <input
            aria-label={`${w.marksPart} ${at + 1}`}
            value={part}
            maxLength={200}
            onChange={(e) => put(at, { part: e.target.value })}
            className={`${box} flex-1 basis-40`}
          />
          <input
            aria-label={`${w.marksPoints} ${at + 1}`}
            value={Number.isFinite(n) && n ? n : ''}
            inputMode="numeric"
            onChange={(e) => put(at, { marks: Number(e.target.value.replace(/\D/g, '')) })}
            className={`${box} w-20`}
          />
          {marks.length > 1 && (
            <button
              type="button"
              aria-label={w.marksRemove(part)}
              onClick={() => change(marks.filter((_, other) => other !== at))}
              className="size-12 cursor-pointer border border-line hover:bg-raised"
            >
              <span aria-hidden="true">×</span>
            </button>
          )}
        </div>
      ))}
      <p role="status" className="my-2">
        {w.marksTotal(total)}
      </p>
      {error && <Wrong id="marks-error">{error}</Wrong>}
      <Button
        label={w.marksAdd}
        kind="quiet"
        onClick={() => change([...marks, { part: '', marks: 0 }])}
      />
    </fieldset>
  );
}
