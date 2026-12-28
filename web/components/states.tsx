'use client';

import Link from 'next/link';
import { Refusal } from '@/lib/api';
import { words } from '@/lib/words';
import { Button } from './button';
import { Tips } from './tips';

/** Grey shapes, shown only if loading takes longer than a moment. */
export function Loading({ tips = false }: { tips?: boolean }) {
  return (
    <>
      <div role="status" className="late">
        <span className="sr-only">{words.working}</span>
        <div className="mb-4 h-11 w-64 max-w-full bg-panel" />
        <div className="mb-3 h-20 bg-panel" />
        <div className="h-20 bg-panel" />
      </div>
      {tips && (
        <div className="late mt-6 max-w-2xl">
          <Tips ask={false} />
        </div>
      )}
    </>
  );
}

export const isClosed = (error: unknown): error is Refusal =>
  error instanceof Refusal && error.type === 'maintenance';

/** Maintenance, in the words that HQ chose. */
export function Closed({ error, again }: { error: Refusal; again: () => void }) {
  return (
    <div role="alert" className="max-w-2xl border-l-[3px] border-brass bg-panel p-6">
      <h1>{error.title}</h1>
      <p className="my-4 whitespace-pre-line">{error.detail}</p>
      <p className="mb-4 text-dust">{words.notices.safe}</p>
      <Button label={words.errors.again} onClick={again} />
    </div>
  );
}

/** The server does not tell whether something is not there, or belongs to someone else. */
export const isMissing = (error: unknown) =>
  error instanceof Refusal && (error.status === 404 || error.status === 422);

export function Missing({ back = '/home', label = words.project.back as string }) {
  return (
    <>
      <h1>{words.errors.missingTitle}</h1>
      <p className="mb-4">{words.errors.missing}</p>
      <Link href={back}>{label}</Link>
    </>
  );
}

export function Fault({ error, again }: { error: unknown; again: () => void }) {
  const known = error instanceof Refusal ? error : undefined;
  return (
    <div role="alert" className="border-alert border-l-[3px] bg-panel p-6">
      <h2 className="text-alert">{known?.title ?? words.errors.title}</h2>
      <p className="mb-4">{known?.detail}</p>
      {known?.code && (
        <p className="mb-4 text-small text-dust">
          {words.errors.code}: {known.code}
        </p>
      )}
      <Button label={words.errors.again} onClick={again} />
    </div>
  );
}
