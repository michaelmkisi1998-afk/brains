'use client';

import { useMutation, useQuery } from '@tanstack/react-query';
import { useEffect, useRef } from 'react';
import { Button } from '@/components/button';
import { Refusal } from '@/lib/api';
import { downloadExport, type Export, oneExport, type Said, say } from '@/lib/exports';
import { isLook } from '@/lib/look';
import type { Rules } from '@/lib/rules';
import { play } from '@/lib/sound';
import { showTime, words } from '@/lib/words';

const w = words.exports;

/** One pair of files: how far it is, the downloads, and every page rule. */
export function OneExport({
  project,
  first,
  rules,
  newest = false,
}: {
  project: string;
  first: Export;
  rules?: Rules;
  newest?: boolean;
}) {
  const { data = first, error } = useQuery({
    queryKey: ['export', project, first.id],
    queryFn: () => oneExport(project, first.id),
    initialData: first,
    enabled: first.status === 'preparing',
    refetchInterval: ({ state }) => (state.data?.status === 'preparing' ? 2000 : false),
  });
  const before = useRef(first.status);
  useEffect(() => {
    if (before.current === 'preparing' && data.status !== 'preparing') {
      play(data.status === 'ready' ? 'comms' : 'error');
    }
    before.current = data.status;
  }, [data.status]);
  const get = useMutation({
    mutationFn: (type: 'docx' | 'pdf') => downloadExport(project, first.id, type),
  });
  const said = data.checks.map((check) =>
    say(check, rules?.rules ?? [], rules?.school?.short_name),
  );
  const about = [
    w.version(data.version),
    data.pages && w.pages(data.pages),
    showTime(data.created_at),
  ]
    .filter(Boolean)
    .join(' · ');
  const lost = error instanceof Refusal && error.status === 0;
  return (
    <article
      aria-label={w.version(data.version)}
      className={newest ? 'bg-panel p-4 sm:p-6' : 'py-4'}
    >
      <div role={newest ? 'status' : undefined}>
        {newest && data.status === 'ready' && (
          <h2>
            {w.done}
            <span className="block font-sans text-body font-normal normal-case">{w.ready}</span>
          </h2>
        )}
        {data.status === 'preparing' && (
          <>
            <p className="font-semibold">
              <span aria-hidden="true">▸ </span>
              {w.preparing}
            </p>
            <p className="text-dust">{lost ? w.waiting : w.leave}</p>
          </>
        )}
        {data.status === 'failed' && (
          <>
            <p className="font-semibold text-alert">
              <span aria-hidden="true">▲ </span>
              {w.failed}
            </p>
            <p>{data.error}</p>
          </>
        )}
      </div>
      <p className="mt-1 text-small text-dust">{about}</p>
      {data.status === 'ready' && (
        <>
          <div className="mt-4 flex flex-wrap gap-3">
            {(['docx', 'pdf'] as const).map((type) => (
              <Button
                key={type}
                kind={newest && type === 'docx' && !isLook(project) ? 'main' : 'quiet'}
                label={type === 'docx' ? w.word : w.pdf}
                aria-label={`${type === 'docx' ? w.word : w.pdf}, ${w.version(data.version)}`}
                busy={get.isPending && get.variables === type}
                onClick={() => get.mutate(type)}
              />
            ))}
          </div>
          {newest && !isLook(project) && <p className="mt-3 text-small text-dust">{w.look}</p>}
          {get.error instanceof Refusal && (
            <p role="alert" className="mt-3 text-alert">
              {get.error.title} {get.error.detail}
            </p>
          )}
          {said.length > 0 && <Checks said={said} open={newest} />}
        </>
      )}
    </article>
  );
}

/** Broken rules come first, with where they are and what to do. */
function Checks({ said, open }: { said: Said[]; open: boolean }) {
  const broken = said.filter((one) => !one.ok);
  const passed = said.filter((one) => one.ok);
  return (
    <details open={open} className="mt-4">
      <summary className="min-h-12 cursor-pointer py-2">
        <span className="font-semibold">{w.checks}: </span>
        {broken.length ? w.broken(broken.length, said.length) : w.allOk(said.length)}
      </summary>
      <ul className="border-t border-raised">
        {[...broken, ...passed].map((one) => (
          <li key={one.name} className="flex gap-3 border-b border-raised py-2">
            <span aria-hidden="true" className={one.ok ? 'text-clear' : 'text-alert'}>
              {one.ok ? '✓' : '▲'}
            </span>
            <span className="sr-only">{one.ok ? w.passed : w.notPassed}. </span>
            <div className="min-w-0">
              <p>
                <span className="font-semibold">{one.name}: </span>
                {one.says}.
              </p>
              {one.pages && <p className="text-small">{one.pages}</p>}
              {one.fix && <p className="text-small text-dust">{one.fix}</p>}
            </div>
          </li>
        ))}
      </ul>
    </details>
  );
}
