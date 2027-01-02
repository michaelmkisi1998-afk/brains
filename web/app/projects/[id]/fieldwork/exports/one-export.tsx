'use client';

import { useMutation, useQuery } from '@tanstack/react-query';
import { useEffect, useRef } from 'react';
import { Button } from '@/components/button';
import { Refusal } from '@/lib/api';
import { fieldApi, RECORD_STATES, type RecordExport } from '@/lib/fieldwork';
import { showSize } from '@/lib/hq';
import { isLook } from '@/lib/look';
import { play } from '@/lib/sound';
import { showTime, words } from '@/lib/words';

const w = words.fieldwork.exports;

/** One file: how far it is, what is in it, and the download. */
export function OneExport({
  project,
  first,
  title,
}: {
  project: string;
  first: RecordExport;
  title: string;
}) {
  // Whether it is finished comes in one answer with what is in it, so a file is never offered early.
  const { data = first, error } = useQuery({
    queryKey: ['record-export', project, first.id],
    queryFn: () => fieldApi(project).export(first.id),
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
  const get = useMutation({ mutationFn: () => fieldApi(project).downloadExport(first.id) });
  const { status, records, incomplete, refusals_left_out, left_out, cut, bytes } = data;
  const time = showTime(data.created_at);
  const about = [
    w.formats[data.format][0],
    RECORD_STATES.filter((one) => data.states.includes(one))
      .map((one) => words.fieldwork.states[one])
      .join(', '),
    data.choices === 'values'
      ? w.codes
      : w.wordsIn(words.forms.languageNames[data.language ?? ''] ?? data.language ?? ''),
    data.refusals && w.withRefusals,
    data.identifying ? w.withNames : w.withoutNames,
    bytes !== null && showSize(bytes),
    time,
  ].filter(Boolean);
  const facts = [
    incomplete ? w.incomplete(incomplete) : '',
    refusals_left_out ? w.refusalsOut(refusals_left_out) : '',
    left_out ? w.leftOut(left_out) : '',
    cut ? w.cut(cut) : '',
  ].filter(Boolean);
  const lost = error instanceof Refusal && error.status === 0;
  const closed = data.identifying && isLook(project);
  return (
    <article aria-label={`${title}, ${time}`}>
      <h3 className="font-semibold">{title}</h3>
      <p className="text-small text-dust">{about.join(' · ')}</p>
      <div role="status" className="mt-2">
        {status === 'preparing' && (
          <>
            <p className="font-semibold">
              <span aria-hidden="true">▸ </span>
              {w.preparing}
            </p>
            <p className="text-dust">{lost ? w.waiting : w.leave}</p>
          </>
        )}
        {status === 'failed' && (
          <>
            <p className="font-semibold text-alert">
              <span aria-hidden="true">▲ </span>
              {w.failed}
            </p>
            <p>{data.error}</p>
          </>
        )}
        {status === 'ready' && (
          <>
            <p className="font-semibold">
              <span aria-hidden="true" className="text-clear">
                ✓{' '}
              </span>
              {w.ready}
            </p>
            <p>{w.records(records ?? 0)}</p>
            {facts.length > 0 && (
              <ul className="list-disc pl-5">
                {facts.map((one) => (
                  <li key={one}>{one}</li>
                ))}
              </ul>
            )}
          </>
        )}
      </div>
      {status === 'ready' &&
        (closed ? (
          <p className="mt-2 text-dust">{w.closedThere}</p>
        ) : (
          <>
            {data.identifying && <p className="mt-2">{w.downloadNames}</p>}
            <Button
              kind="quiet"
              className="mt-3"
              label={w.download}
              aria-label={w.downloadOf(title, time)}
              busy={get.isPending}
              onClick={() => get.mutate()}
            />
          </>
        ))}
      {get.error instanceof Refusal && (
        <p role="alert" className="mt-3 text-alert">
          {get.error.inFull}
        </p>
      )}
    </article>
  );
}
