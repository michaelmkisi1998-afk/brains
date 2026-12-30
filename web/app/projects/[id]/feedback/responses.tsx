'use client';

import { useMutation, useQuery } from '@tanstack/react-query';
import { useEffect, useRef } from 'react';
import { Button } from '@/components/button';
import { Fault, Loading } from '@/components/states';
import { Refusal } from '@/lib/api';
import { isLook } from '@/lib/look';
import {
  downloadResponse,
  everyResponse,
  makeResponse,
  oneResponse,
  type Response,
  responsesKey,
  type Which,
} from '@/lib/orders';
import { play } from '@/lib/sound';
import { showTime, words } from '@/lib/words';

const w = words.orders.table;

/** The files for the supervisor: a button to make them, the newest ones, and the older ones. */
export function Responses({ project, document }: { project: string; document: string }) {
  const looking = isLook(project);
  const { data, error, refetch } = useQuery({
    queryKey: responsesKey(project, document),
    queryFn: () => everyResponse(project, document),
  });
  const make = useMutation({
    mutationFn: () => makeResponse(project, document),
    onSettled: () => refetch(),
  });
  const [newest, ...earlier] = data ?? [];
  return (
    <>
      {!looking && <Button label={w.button} busy={make.isPending} onClick={() => make.mutate()} />}
      {make.error instanceof Refusal && (
        <p role="alert" className="mt-4 border-l-[3px] border-alert bg-panel p-4">
          {make.error.inFull}
        </p>
      )}
      <div className="mt-4">
        {error ? <Fault error={error} again={refetch} /> : !data && <Loading />}
        {looking && data?.length === 0 && <p>{w.noneThere}</p>}
        {newest && <OneResponse key={newest.id} project={project} first={newest} newest />}
      </div>
      {earlier.length > 0 && (
        <details className="mt-4">
          <summary className="min-h-12 cursor-pointer py-3 font-semibold">{w.earlier}</summary>
          <ul className="border-t border-raised">
            {earlier.map((one) => (
              <li key={one.id} className="border-b border-raised">
                <OneResponse project={project} first={one} />
              </li>
            ))}
          </ul>
        </details>
      )}
    </>
  );
}

function OneResponse({
  project,
  first,
  newest = false,
}: {
  project: string;
  first: Response;
  newest?: boolean;
}) {
  const { data = first, error } = useQuery({
    queryKey: ['response', project, first.id],
    queryFn: () => oneResponse(project, first.id),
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
    mutationFn: ({ which, type }: { which: Which; type: 'docx' | 'pdf' }) =>
      downloadResponse(project, first.id, which, type),
  });
  const about = w.about(data.version, showTime(data.created_at));
  const lost = error instanceof Refusal && error.status === 0;
  return (
    <article aria-label={about} className={newest ? 'bg-panel p-4 sm:p-6' : 'py-4'}>
      <div role={newest ? 'status' : undefined}>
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
        {data.status === 'ready' && newest && <p className="font-semibold">{w.ready}</p>}
      </div>
      <p className="text-small text-dust">{about}</p>
      {data.status === 'ready' && (
        <>
          <p>{w.open(data.open, data.comments)}</p>
          <div className="mt-4 grid gap-6 md:grid-cols-2">
            {(['table', 'changes'] as const).map((which) => (
              <section key={which} aria-label={w.files[which][0]}>
                <h3 className="font-semibold">{w.files[which][0]}</h3>
                <p className="mb-3 text-small">{w.files[which][1]}</p>
                <div className="flex flex-wrap gap-2">
                  {(['docx', 'pdf'] as const).map((type) => {
                    const label = type === 'docx' ? w.word : w.pdf;
                    return (
                      <Button
                        key={type}
                        kind="quiet"
                        label={label}
                        aria-label={`${label}: ${w.files[which][0]}, ${about}`}
                        busy={
                          get.isPending &&
                          get.variables.which === which &&
                          get.variables.type === type
                        }
                        onClick={() => get.mutate({ which, type })}
                      />
                    );
                  })}
                </div>
              </section>
            ))}
          </div>
          {get.error instanceof Refusal && (
            <p role="alert" className="mt-3 text-alert">
              {get.error.inFull}
            </p>
          )}
        </>
      )}
    </article>
  );
}
