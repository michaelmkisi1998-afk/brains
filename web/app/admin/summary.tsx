'use client';

import { useQuery } from '@tanstack/react-query';
import Link from 'next/link';
import { Fault, Loading } from '@/components/states';
import { api, ask } from '@/lib/api';
import { HQ } from '@/lib/hq';
import { words } from '@/lib/words';
import { Head } from './parts';

const w = words.hq.summary;

export const useSummary = () =>
  useQuery({
    queryKey: [...HQ, 'summary'],
    queryFn: () => ask(api.GET('/api/v1/hq/summary')),
    refetchInterval: 30_000,
  });

/** What needs somebody comes first, then the numbers. */
export function Summary() {
  const { data, error, refetch } = useSummary();
  if (!data) {
    return (
      <>
        <Head of="/admin" />
        {error ? <Fault error={error} again={refetch} /> : <Loading />}
      </>
    );
  }
  const needs = [
    { n: data.stuck_jobs, says: w.stuck(data.stuck_jobs), to: '/admin/engine' },
    { n: data.faults_today, says: w.faults(data.faults_today), to: '/admin/engine' },
    { n: data.open_requests, says: w.requests(data.open_requests), to: '/admin/support' },
  ].filter(({ n }) => n > 0);
  const numbers = [
    [w.researchers, data.researchers],
    [w.active, data.active_this_week],
    [w.faultsToday, data.faults_today],
    [w.open, data.open_requests],
  ] as const;
  return (
    <>
      <Head of="/admin" />
      <section>
        <h2>{w.needs}</h2>
        {needs.length ? (
          <ul className="mt-2 border-t border-raised">
            {needs.map(({ says, to }) => (
              <li
                key={says}
                className="flex flex-wrap items-center justify-between gap-x-6 border-b border-raised px-3"
              >
                <span className="py-2">
                  <span aria-hidden="true" className="text-brass">
                    ▲{' '}
                  </span>
                  {says}
                </span>
                <Link
                  href={to}
                  aria-label={`${w.look}: ${says}`}
                  className="inline-flex min-h-12 items-center"
                >
                  {w.look}
                </Link>
              </li>
            ))}
          </ul>
        ) : (
          <p className="mt-2">
            <span aria-hidden="true" className="text-clear">
              ✓{' '}
            </span>
            {w.fine}
          </p>
        )}
      </section>
      <section className="mt-10">
        <h2>{w.numbers}</h2>
        <dl className="mt-2 max-w-xl border-t border-raised">
          {numbers.map(([name, n]) => (
            <div key={name} className="flex justify-between gap-6 border-b border-raised px-3 py-2">
              <dt>{name}</dt>
              <dd className="font-semibold tabular-nums">{n.toLocaleString('en-GB')}</dd>
            </div>
          ))}
        </dl>
      </section>
    </>
  );
}
