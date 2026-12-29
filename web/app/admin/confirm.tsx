'use client';

import { type ReactNode, useLayoutEffect, useRef, useState } from 'react';
import { Button } from '@/components/button';
import { CodeField } from '@/components/code-field';
import { type Errors, Problems, useSend } from '@/components/form';
import { words } from '@/lib/words';

const w = words.hq;
type Label = string | readonly [string, string];

/** Says what will happen, and asks for a new code. Nothing happens before that. */
export function Confirm({
  title,
  body,
  button,
  danger = false,
  children,
  check = () => ({}),
  send,
  done,
  close,
}: {
  title: string;
  body: string;
  button: Label;
  danger?: boolean;
  /** Other questions, above the one for the code. */
  children?: (form: { errors: Errors }) => ReactNode;
  check?: () => Errors;
  send: (code: string) => Promise<void>;
  /** Called when the box has gone, so that the page can take the focus. */
  done?: () => void;
  close: () => void;
}) {
  const [code, setCode] = useState('');
  const box = useRef<HTMLDialogElement>(null);
  const safe = useRef<HTMLDivElement>(null);
  useLayoutEffect(() => {
    const dialog = box.current;
    dialog?.showModal();
    safe.current?.querySelector('button')?.focus();
    return () => dialog?.close(); // Gives the focus back to where it was.
  }, []);
  const form = useSend(
    () => ({
      ...check(),
      ...(code.trim().length >= 6 ? {} : { code: words.missing.code }),
    }),
    async () => {
      await send(code);
      close();
      done?.();
    },
  );
  return (
    <dialog
      ref={box}
      aria-labelledby="confirm"
      onCancel={(e) => {
        e.preventDefault();
        if (!form.busy) close();
      }}
      className={`m-auto w-full max-w-xl border-t-[3px] bg-panel p-6 text-bone backdrop:bg-night/80 ${danger ? 'border-alert' : 'border-brass'}`}
    >
      <form noValidate onSubmit={form.submit}>
        <h2 id="confirm">{title}</h2>
        <p className="my-4 whitespace-pre-line">{body}</p>
        <Problems form={form} />
        {children?.(form)}
        <CodeField value={code} change={setCode} error={form.errors.code} hint={w.codeHint} />
        <div ref={safe} className="flex flex-wrap gap-2">
          <Button
            label={w.cancel}
            kind="quiet"
            data-sound="back"
            onClick={() => !form.busy && close()}
          />
          <Button type="submit" label={button} kind={danger ? 'danger' : 'main'} busy={form.busy} />
        </div>
      </form>
    </dialog>
  );
}
