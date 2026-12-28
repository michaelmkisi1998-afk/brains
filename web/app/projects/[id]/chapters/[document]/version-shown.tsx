'use client';

import { useQuery } from '@tanstack/react-query';
import { useEffect, useRef, useState } from 'react';
import { Button } from '@/components/button';
import { Blocks } from '@/components/paper';
import { Fault, Loading } from '@/components/states';
import { Refusal } from '@/lib/api';
import type { DocumentApi, Version } from '@/lib/documents';
import { words } from '@/lib/words';
import type { Savers } from './use-savers';

const w = words.versions;

/** One saved version, to read. It changes nothing until it is brought back. */
export function VersionShown({
  version,
  project,
  savers,
  calls,
  refresh,
  say,
  close,
}: {
  version: Version;
  project: string;
  savers: Savers;
  calls: DocumentApi;
  refresh: () => Promise<void>;
  say: (text: string) => void;
  close: () => void;
}) {
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState('');
  const box = useRef<HTMLDivElement>(null);
  // biome-ignore lint/correctness/useExhaustiveDependencies: each version that is opened takes the focus.
  useEffect(() => box.current?.focus(), [version.id]);
  const { data, error, refetch } = useQuery({
    queryKey: ['version', version.id], // It never changes, so it is asked for once.
    queryFn: () => calls.version(version.id),
    staleTime: Number.POSITIVE_INFINITY,
  });
  async function bringBack() {
    setBusy(true);
    setProblem('');
    try {
      if (!(await savers.saveAll())) throw new Refusal('', 409, w.unsent, '', '');
      await calls.bringBack(version.id);
      await refresh();
      say(w.broughtBack(version.number));
      close();
    } catch (error) {
      if (!(error instanceof Refusal)) throw error;
      setProblem(`${error.title} ${error.detail}`);
      setBusy(false);
    }
  }
  return (
    <>
      <div
        ref={box}
        tabIndex={-1}
        className="mb-4 border-l-[3px] border-intel bg-panel p-4 outline-none"
      >
        <p className="font-semibold">{w.looking(version.number)}</p>
        <p className="mb-3">{w.undo}</p>
        {problem && (
          <p role="alert" className="mb-3 text-alert">
            {problem}
          </p>
        )}
        <div className="flex flex-wrap gap-2">
          <Button label={w.leave} kind="quiet" onClick={close} />
          <Button label={w.back} kind="quiet" busy={busy} onClick={bringBack} />
        </div>
      </div>
      {error ? <Fault error={error} again={refetch} /> : !data && <Loading />}
      {data && (
        <article aria-label={w.number(version.number)} className="paper">
          {data.sections.map((section) => (
            <section key={section.section_id}>
              {section.heading && <h2>{section.heading}</h2>}
              <Blocks blocks={section.blocks} project={project} />
            </section>
          ))}
        </article>
      )}
    </>
  );
}
