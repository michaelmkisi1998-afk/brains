'use client';

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Button, Titled } from '@/components/button';
import { Fault, Loading } from '@/components/states';
import { api, ask } from '@/lib/api';
import { HQ, type Job, showSize } from '@/lib/hq';
import { showTime, words } from '@/lib/words';
import { Head, useSaid } from '../parts';

const w = words.hq.engine;
const KEY = [...HQ, 'engine'];

export function EngineRoom() {
  const { say, shown } = useSaid();
  const { data, error, refetch } = useQuery({
    queryKey: KEY,
    queryFn: () => ask(api.GET('/api/v1/hq/engine')),
    refetchInterval: 10_000,
  });
  if (!data) {
    return (
      <>
        <Head of="/admin/engine" />
        {error ? <Fault error={error} again={refetch} /> : <Loading />}
      </>
    );
  }
  const numbers = [
    [w.stuck, data.stuck, data.stuck > 0],
    [w.failed, data.failed_today, data.failed_today > 0],
    [w.waiting, data.waiting, false],
    [w.running, data.running, false],
    [w.storage, showSize(data.storage_bytes), false],
  ] as const;
  return (
    <>
      <Head of="/admin/engine" />
      {shown}
      <section>
        <h2>
          <Titled of={w.backups} />
        </h2>
        <p className="mt-1">
          <span aria-hidden="true" className={data.last_backup_at ? 'text-clear' : 'text-alert'}>
            {data.last_backup_at ? '✓' : '▲'}{' '}
          </span>
          {data.last_backup_at ? w.lastBackup(showTime(data.last_backup_at)) : w.noBackup}
        </p>
      </section>
      <section className="mt-8">
        <h2>
          <Titled of={w.jobs} />
        </h2>
        <dl className="mt-2 max-w-xl border-t border-raised">
          {numbers.map(([name, n, bad]) => (
            <div key={name} className="flex justify-between gap-6 border-b border-raised px-3 py-2">
              <dt>
                {bad && (
                  <span aria-hidden="true" className="text-alert">
                    ▲{' '}
                  </span>
                )}
                {name}
              </dt>
              <dd className="shrink-0 font-semibold tabular-nums">{n}</dd>
            </div>
          ))}
        </dl>
        {data.jobs.length === 0 && <p className="mt-4">{w.noJobs}</p>}
        <ul className="mt-4">
          {data.jobs.map((job) => (
            <OneJob key={job.id} job={job} say={say} />
          ))}
        </ul>
      </section>
      <section className="mt-8">
        <h2>
          <Titled of={w.faults} />
        </h2>
        {data.faults.length === 0 && <p className="mt-1">{w.noFaults}</p>}
        <ul className="mt-2">
          {data.faults.map((fault) => (
            <li
              key={`${fault.source}${fault.message}${fault.last_at}`}
              className="border-b border-raised px-3 py-2"
            >
              <p>{fault.message}</p>
              <p className="text-small text-dust">
                {fault.source} · {w.times(fault.times)}, {w.last} {showTime(fault.last_at)}
              </p>
            </li>
          ))}
        </ul>
      </section>
    </>
  );
}

function OneJob({ job, say }: { job: Job; say: (text: string, how?: { bad?: boolean }) => void }) {
  const store = useQueryClient();
  const act = useMutation({
    mutationFn: (again: boolean) => {
      const params = { params: { path: { job_id: job.id } } };
      return ask(
        again
          ? api.POST('/api/v1/hq/jobs/{job_id}/again', params)
          : api.POST('/api/v1/hq/jobs/{job_id}/cancel', params),
      );
    },
    onSuccess: (engine, again) => {
      store.setQueryData(KEY, engine);
      say(again ? w.startedAgain : w.cancelled);
    },
    onError: (problem) => {
      store.invalidateQueries({ queryKey: KEY });
      say(problem.message, { bad: true });
    },
  });
  const failed = job.status === 'failed';
  const label = failed ? w.again : w.cancel;
  const kind = w.kinds[job.kind] ?? job.kind;
  return (
    <li className="flex flex-wrap items-center justify-between gap-x-6 gap-y-2 border-b border-raised px-3 py-3">
      <div className="min-w-0 flex-1 basis-60">
        <p>
          <span aria-hidden="true" className={failed ? 'text-alert' : 'text-dust'}>
            {failed ? '▲' : '○'}{' '}
          </span>
          <span id={`job-${job.id}`} className="font-semibold">
            {kind}
          </span>{' '}
          · {w.statuses[job.status] ?? job.status}
        </p>
        <p className="text-small text-dust">
          {showTime(job.created_at)} · {w.tries(job.attempts)}
          {job.status === 'queued' && job.not_before && (
            <>
              {' · '}
              {w.planned(showTime(job.not_before))}
            </>
          )}
        </p>
        {(job.error_detail || job.error_type) && (
          <p className="text-small">{job.error_detail || job.error_type}</p>
        )}
      </div>
      <Button
        kind="quiet"
        label={label}
        busy={act.isPending}
        aria-describedby={`job-${job.id}`}
        onClick={() => act.mutate(failed)}
      />
    </li>
  );
}
