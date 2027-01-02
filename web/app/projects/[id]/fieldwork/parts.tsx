'use client';

import { useQuery } from '@tanstack/react-query';
import Link from 'next/link';
import { type ReactNode, useLayoutEffect, useRef } from 'react';
import { CELL } from '@/app/admin/parts';
import { Brief } from '@/components/area-head';
import { Button, TwoLines } from '@/components/button';
import { Problems, useSend } from '@/components/form';
import {
  fieldApi,
  type RecordState,
  recordExportsPath,
  recordsPath,
  teamKey,
  teamPath,
} from '@/lib/fieldwork';
import { formKey, formsApi, formsKey } from '@/lib/forms';
import { isLook } from '@/lib/look';
import { words } from '@/lib/words';

const w = words.fieldwork;
type Part = keyof typeof w.parts;
const PATH: Record<Part, (project: string) => string> = {
  team: teamPath,
  records: recordsPath,
  exports: recordExportsPath,
};

/** The three pages of the deployment, and the title of the one that is open. */
export function FieldHead({
  project,
  part,
  help,
  children,
}: {
  project: string;
  part: Part;
  help: string;
  children?: ReactNode;
}) {
  const [title, plain] = part === 'team' ? words.areas.names.deployment : w.parts[part];
  return (
    <>
      <nav aria-label={w.menu} className="mb-6 flex flex-wrap gap-2">
        {(Object.keys(w.parts) as Part[]).map((one) => (
          <Link
            key={one}
            href={PATH[one](project)}
            aria-current={one === part ? 'page' : undefined}
            className="flex min-h-12 flex-col justify-center border border-line px-3 py-1 text-bone no-underline hover:bg-raised aria-[current]:border-brass aria-[current]:bg-raised"
          >
            <TwoLines of={w.parts[one]} />
          </Link>
        ))}
      </nav>
      <header className="mb-4 flex flex-wrap items-start justify-between gap-x-6 gap-y-3">
        <div className="min-w-0">
          <h1>{title}</h1>
          <p className="text-dust">{plain}</p>
        </div>
        {children}
      </header>
      {!isLook(project) && <Brief>{help}</Brief>}
    </>
  );
}

const SIGN: Record<RecordState, [string, string]> = {
  new: ['○', 'text-intel'],
  review: ['▲', 'text-brass'],
  conflict: ['◆', 'text-alert'],
  accepted: ['✓', 'text-clear'],
  flagged: ['■', 'text-brass'],
  set_aside: ['–', 'text-dust'],
};
export const StateTag = ({ of }: { of: RecordState }) => (
  <span>
    <span aria-hidden="true" className={SIGN[of][1]}>
      {SIGN[of][0]}
      {'\u00a0'}
    </span>
    {w.states[of]}
  </span>
);

/** One cell of a table. On a phone, where the head of the table is gone, it says what it is. */
export const Cell = ({ name, children }: { name: string; children: ReactNode }) => (
  <td className={`${CELL} tabular-nums`}>
    <span className="text-dust md:hidden">{name}: </span>
    {children}
  </td>
);

/** Names and values, such as when something happened. */
export const Facts = ({ of }: { of: [name: string, value: ReactNode][] }) => (
  <dl className="mt-4 grid max-w-2xl gap-x-6 sm:grid-cols-[auto_minmax(0,1fr)]">
    {of.map(([name, value]) => (
      <div key={name} className="contents">
        <dt className="text-dust">{name}</dt>
        <dd className="max-sm:mb-2">{value}</dd>
      </div>
    ))}
  </dl>
);

// Asked for on more than one page

export const useTeam = (project: string) =>
  useQuery({ queryKey: teamKey(project), queryFn: fieldApi(project).team });
export const useForms = (project: string) =>
  useQuery({ queryKey: formsKey(project), queryFn: formsApi(project).every });
/** A published version. It never changes, so it is asked for once. */
export const useVersion = (project: string, form = '', number = 0) =>
  useQuery({
    queryKey: [...formKey(project, form), 'version', number],
    queryFn: () => formsApi(project).published(form, number),
    staleTime: Number.POSITIVE_INFINITY,
    enabled: !!form && !!number,
  });

/** Says what will happen before something that takes away. The safe choice has the focus. */
export function Sure({
  title,
  body,
  go,
  keep,
  act,
  close,
}: {
  title: string;
  body: string;
  go: readonly [string, string];
  keep: string;
  act: () => Promise<void>;
  close: () => void;
}) {
  const box = useRef<HTMLDialogElement>(null);
  const safe = useRef<HTMLDivElement>(null);
  useLayoutEffect(() => {
    const dialog = box.current;
    dialog?.showModal();
    safe.current?.querySelector('button')?.focus();
    return () => dialog?.close(); // Gives the focus back to where it was.
  }, []);
  const form = useSend(() => ({}), act);
  const leave = () => !form.busy && close();
  return (
    <dialog
      ref={box}
      aria-labelledby="sure"
      onCancel={(e) => {
        e.preventDefault();
        leave();
      }}
      className="m-auto w-full max-w-xl border-t-[3px] border-alert bg-panel p-6 text-bone backdrop:bg-night/80"
    >
      <h2 id="sure">{title}</h2>
      <p className="my-4">{body}</p>
      <Problems form={form} />
      <div ref={safe} className="flex flex-wrap gap-2">
        <Button label={keep} kind="quiet" data-sound="back" onClick={leave} />
        <Button label={go} kind="danger" busy={form.busy} onClick={() => form.submit()} />
      </div>
    </dialog>
  );
}
