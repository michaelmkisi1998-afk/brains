'use client';

import { useState } from 'react';
import { Button } from '@/components/button';
import { Refusal } from '@/lib/api';
import type { Text } from '@/lib/blocks';
import { type Draft, drop } from '@/lib/device-store';
import type { DocumentApi } from '@/lib/documents';
import { sameKey } from '@/lib/repeat';
import { words } from '@/lib/words';

const w = words.editor.gone;

/** Text whose section was removed. It can go back as a new section, or be let go. */
export function PutBack({
  text,
  after,
  calls,
  forget,
  done,
}: {
  text: Text;
  after: string | null;
  calls: DocumentApi;
  forget: () => Promise<void>;
  done: (id?: string) => Promise<void>;
}) {
  const [keyFor] = useState(sameKey);
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState('');
  async function run(back: boolean) {
    setBusy(true);
    setProblem('');
    try {
      let id: string | undefined;
      if (back) {
        const heading = text.heading.trim() || w.name;
        const made = await calls.add(
          heading,
          text.level,
          after,
          keyFor(heading, text.level, after),
        );
        await calls.write(made.id, { ...text, heading }, made.row_version);
        id = made.id;
      }
      await forget(); // Only now, because the text must never be in no place at all.
      await done(id);
    } catch (error) {
      if (!(error instanceof Refusal)) throw error;
      setProblem(`${error.title} ${error.detail}`);
    } finally {
      setBusy(false);
    }
  }
  return (
    <>
      {problem && (
        <p role="alert" className="mb-2 text-alert">
          {problem}
        </p>
      )}
      <div className="flex flex-wrap gap-2">
        <Button label={w.back} kind="quiet" busy={busy} onClick={() => run(true)} />
        <Button label={w.drop} kind="quiet" busy={busy} onClick={() => run(false)} />
      </div>
    </>
  );
}

export function Lonely({
  draft,
  ...rest
}: {
  draft: Draft;
  after: string | null;
  calls: DocumentApi;
  done: (id?: string) => Promise<void>;
}) {
  return (
    <div className="py-2">
      <p className="mb-2">
        <span className="font-semibold">{draft.text.heading || words.paper.noHeading}</span>.{' '}
        {w.title}.
      </p>
      <PutBack text={draft.text} forget={() => drop('drafts', draft.key)} {...rest} />
    </div>
  );
}
