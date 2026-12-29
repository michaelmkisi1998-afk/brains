'use client';

import Link from 'next/link';
import { api, ask } from '@/lib/api';
import { type Action, hasDetails, showDetail } from '@/lib/hq';
import { showTime, words } from '@/lib/words';
import { Head, useList } from '../parts';

const w = words.hq.logbook;

export function Logbook() {
  const { rows, more, instead } = useList(
    ['logbook'],
    (cursor) => ask(api.GET('/api/v1/hq/logbook', { params: { query: { cursor } } })),
    30_000,
  );
  return (
    <>
      <Head of="/admin/logbook">{w.line}</Head>
      {instead}
      {rows?.length === 0 && <p>{w.none}</p>}
      <ol className="border-t border-raised">
        {rows?.map((line) => (
          <Line key={line.id} line={line} />
        ))}
      </ol>
      {more}
    </>
  );
}

function Line({ line }: { line: Action }) {
  const about = line.target_name
    ? { id: line.target_id, name: line.target_name }
    : { id: line.person_id, name: line.person_name };
  return (
    <li className="grid gap-x-6 border-b border-raised px-3 py-3 md:grid-cols-[11rem_minmax(0,1fr)]">
      <p className="text-small text-dust tabular-nums">{showTime(line.created_at)}</p>
      <div className="min-w-0">
        <p>
          <span className="font-semibold">{w.actions[line.action] ?? line.action}</span>
          {about.name && about.id && (
            <>
              {': '}
              <Link href={`/admin/people/${about.id}`}>{about.name}</Link>
            </>
          )}
          <span className="text-dust"> · {line.actor_name ?? w.someone}</span>
        </p>
        {hasDetails(line) && (
          <dl className="mt-1 grid grid-cols-[auto_minmax(0,1fr)] gap-x-4 text-small">
            <dt className="text-dust">{w.from}</dt>
            <dd>{showDetail(line.action, line.details.old)}</dd>
            <dt className="text-dust">{w.to}</dt>
            <dd>{showDetail(line.action, line.details.new)}</dd>
          </dl>
        )}
        {line.reason && (
          <p className="mt-1 text-small">
            {w.reason}: {line.reason}
          </p>
        )}
      </div>
    </li>
  );
}
