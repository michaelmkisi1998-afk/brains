'use client';

import { type ComponentProps, type ReactNode, useEffect, useId, useRef, useState } from 'react';
import { Refusal } from '@/lib/api';
import { play } from '@/lib/sound';
import { words } from '@/lib/words';

export type Errors = Record<string, string>;

export const isEmail = (text: string) => /^\S+@\S+\.\S+$/.test(text.trim());

/** Checks the answers, sends them, and keeps everything typed if something is wrong. */
export function useSend(check: () => Errors, send: () => Promise<void>) {
  const [wrong, setWrong] = useState(false);
  // Worked out again with every letter, so that an error goes as soon as the answer is right. If it
  // went when the person leaves the field, the page would move and their click would miss.
  const errors = wrong ? check() : {};
  const [refusal, setRefusal] = useState<Refusal>();
  const [busy, setBusy] = useState(false);
  const [tries, setTries] = useState(0);
  return {
    errors,
    refusal,
    busy,
    tries,
    submit: async (event?: { preventDefault: () => void }) => {
      event?.preventDefault();
      if (busy) return;
      const failed = Object.keys(check()).length > 0;
      setWrong(failed);
      setRefusal(undefined);
      if (failed) return setTries((n) => n + 1);
      setBusy(true);
      try {
        await send();
      } catch (error) {
        if (!(error instanceof Refusal)) throw error;
        setRefusal(error);
        setTries((n) => n + 1);
      } finally {
        setBusy(false);
      }
    },
  };
}

/** What is wrong, at the top of the form. It takes the focus so that nobody misses it. */
export function Problems({
  form,
  children,
}: {
  form: { errors: Errors; refusal?: Refusal; tries: number };
  children?: ReactNode;
}) {
  const box = useRef<HTMLDivElement>(null);
  const list = Object.entries(form.errors);
  // biome-ignore lint/correctness/useExhaustiveDependencies: each new try moves the focus here.
  useEffect(() => {
    if (!box.current) return;
    box.current.focus();
    play('error');
  }, [form.tries]);
  if (!list.length && !form.refusal) return null;
  return (
    <div
      ref={box}
      tabIndex={-1}
      role="alert"
      className="border-alert mb-6 border-l-[3px] bg-raised p-4"
    >
      <p className="font-semibold text-alert">{form.refusal?.title ?? words.problems}</p>
      {form.refusal && <p>{form.refusal.detail}</p>}
      {form.refusal?.code && (
        <p className="text-small text-dust">
          {words.errors.code}: {form.refusal.code}
        </p>
      )}
      <ul>
        {list.map(([field, problem]) => (
          <li key={field}>
            <a href={`#${field}`}>{problem}</a>
          </li>
        ))}
      </ul>
      {children}
    </div>
  );
}

const BOX = 'mt-1 block w-full min-h-12 border border-line bg-raised px-3 text-bone';

/** For more than one line. */
export function Area({
  id,
  label,
  hint,
  error,
  ...input
}: { id: string; label: string; hint?: string; error?: string } & ComponentProps<'textarea'>) {
  const extra = useId();
  return (
    <div className="mb-4">
      <label htmlFor={id} className="font-semibold">
        {label}
      </label>
      {hint && (
        <p id={`${extra}h`} className="text-small text-dust">
          {hint}
        </p>
      )}
      <textarea
        rows={3}
        {...input}
        id={id}
        name={id}
        aria-invalid={error ? true : undefined}
        aria-describedby={
          `${hint ? `${extra}h` : ''} ${error ? `${extra}e` : ''}`.trim() || undefined
        }
        className={`${BOX} field-sizing-content min-h-24 py-2 ${error ? 'border-alert border-2' : ''}`}
      />
      {error && <Wrong id={`${extra}e`}>{error}</Wrong>}
    </div>
  );
}

const Wrong = ({ id, children }: { id: string; children: string }) => (
  <p id={id} className="mt-2 text-small text-alert">
    <span aria-hidden="true">▲ </span>
    {children}
  </p>
);

export function Field({
  id,
  label,
  plain,
  hint,
  error,
  ...input
}: {
  id: string;
  label: string;
  plain?: string;
  hint?: string;
  error?: string;
} & ComponentProps<'input'>) {
  const [shown, setShown] = useState(false);
  const extra = useId();
  const secret = input.type === 'password';
  return (
    <div className="mb-4">
      <label htmlFor={id}>
        <span className="font-semibold">{label}</span>
        {plain && <span className="text-small text-dust"> · {plain}</span>}
      </label>
      {hint && (
        <p id={`${extra}h`} className="text-small text-dust">
          {hint}
        </p>
      )}
      <div className="relative">
        <input
          {...input}
          id={id}
          name={id}
          type={secret && shown ? 'text' : input.type}
          aria-invalid={error ? true : undefined}
          aria-describedby={
            `${hint ? `${extra}h` : ''} ${error ? `${extra}e` : ''}`.trim() || undefined
          }
          className={`${BOX} ${secret ? 'pr-20' : ''} ${error ? 'border-alert border-2' : ''}`}
        />
        {secret && (
          <button
            type="button"
            aria-label={shown ? words.hidePassword : words.showPassword}
            onClick={() => setShown(!shown)}
            className="absolute inset-y-0 right-0 min-w-16 cursor-pointer px-3 text-intel underline"
          >
            {shown ? words.hide : words.show}
          </button>
        )}
      </div>
      {error && <Wrong id={`${extra}e`}>{error}</Wrong>}
    </div>
  );
}

export function Choice({
  id,
  label,
  hint,
  options,
  empty,
  ...select
}: {
  id: string;
  label: ReactNode;
  hint?: string;
  empty?: string;
  options: Record<string, string>;
} & ComponentProps<'select'>) {
  return (
    <div className="mb-4">
      <label htmlFor={id}>{label}</label>
      {hint && <p className="text-small text-dust">{hint}</p>}
      <select {...select} id={id} name={id} className={BOX}>
        {empty && <option value="">{empty}</option>}
        {Object.entries(options).map(([value, text]) => (
          <option key={value} value={value}>
            {text}
          </option>
        ))}
      </select>
    </div>
  );
}

/** One of a few, each with a line that explains it. */
export function Pick<T extends string>({
  name,
  legend,
  from,
  words: says,
  value,
  pick,
}: {
  name: string;
  legend: string;
  from: readonly T[];
  words: Record<T, readonly [string, string]>;
  value: T;
  pick: (one: T) => void;
}) {
  return (
    <fieldset className="mb-4 min-w-0">
      <legend className="mb-1 font-semibold">{legend}</legend>
      {from.map((one) => (
        <label key={one} className="flex min-h-12 cursor-pointer items-center gap-3 py-1">
          <input
            type="radio"
            name={name}
            checked={value === one}
            onChange={() => pick(one)}
            className="size-5 shrink-0 accent-brass"
          />
          <span>
            {says[one][0]}
            <span className="block text-small text-dust">{says[one][1]}</span>
          </span>
        </label>
      ))}
    </fieldset>
  );
}
