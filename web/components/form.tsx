'use client';

import { type ComponentProps, type ReactNode, useEffect, useId, useRef, useState } from 'react';
import { Refusal } from '@/lib/api';
import { words } from '@/lib/words';

export type Errors = Record<string, string>;

export const isEmail = (text: string) => /^\S+@\S+\.\S+$/.test(text.trim());

/** Checks the answers, sends them, and keeps everything typed if something is wrong. */
export function useSend(check: () => Errors, send: () => Promise<void>) {
  const [errors, setErrors] = useState<Errors>({});
  const [refusal, setRefusal] = useState<Refusal>();
  const [busy, setBusy] = useState(false);
  const [tries, setTries] = useState(0);
  return {
    errors,
    refusal,
    busy,
    tries,
    /** Call when a field changes. The error goes as soon as the answer is right. */
    recheck: () => setErrors((old) => (Object.keys(old).length ? check() : old)),
    submit: async (event?: { preventDefault: () => void }) => {
      event?.preventDefault();
      if (busy) return;
      const found = check();
      setErrors(found);
      setRefusal(undefined);
      if (Object.keys(found).length) return setTries((n) => n + 1);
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
  useEffect(() => box.current?.focus(), [form.tries]);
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
      {error && (
        <p id={`${extra}e`} className="text-small text-alert">
          <span aria-hidden="true">▲ </span>
          {error}
        </p>
      )}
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
