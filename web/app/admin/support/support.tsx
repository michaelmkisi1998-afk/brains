'use client';

import { useQuery, useQueryClient } from '@tanstack/react-query';
import Link from 'next/link';
import { useState } from 'react';
import { Button } from '@/components/button';
import { Area, type Errors, Problems, useSend } from '@/components/form';
import { Fault, Loading } from '@/components/states';
import { api, ask } from '@/lib/api';
import { HQ, type Request } from '@/lib/hq';
import { showTime, words } from '@/lib/words';
import { Filter, Head, useKept, useSaid } from '../parts';

const w = words.hq.support;
type Status = keyof typeof w.filters;

export function Support() {
  const [status, setStatus] = useKept<Status>('status', 'open');
  const { say, shown } = useSaid();
  const { data, error, refetch } = useQuery({
    queryKey: [...HQ, 'support', status],
    queryFn: () =>
      ask(api.GET('/api/v1/hq/support', { params: { query: { status: status || undefined } } })),
    refetchInterval: 30_000,
  });
  return (
    <>
      <Head of="/admin/support" />
      {shown}
      <Filter label={w.show} options={w.filters} value={status} change={setStatus} />
      {error ? <Fault error={error} again={refetch} /> : !data && <Loading />}
      {data?.items.length === 0 && (
        <p role="status" className="mt-6">
          {w.none}
        </p>
      )}
      <ul>
        {data?.items.map((one) => (
          <li key={one.id} className="mt-4 max-w-3xl bg-panel p-4">
            <One request={one} done={() => say(w.sent)} />
          </li>
        ))}
      </ul>
    </>
  );
}

function One({ request, done }: { request: Request; done: () => void }) {
  const [open, setOpen] = useState(false);
  return (
    <>
      <p className="flex flex-wrap items-baseline gap-x-4">
        <Link
          href={`/admin/people/${request.user_id}`}
          className="inline-flex min-h-12 items-center font-semibold"
        >
          {request.full_name ?? words.hq.unknown}
        </Link>
        <span className="text-small text-dust">{showTime(request.created_at)}</span>
      </p>
      <p className="mb-3 whitespace-pre-line">{request.message}</p>
      {request.answer ? (
        <div className="border-l-[3px] border-clear pl-3">
          <p className="text-small text-dust">{w.answered}</p>
          <p className="whitespace-pre-line">{request.answer}</p>
        </div>
      ) : open ? (
        <Reply id={request.id} done={done} close={() => setOpen(false)} />
      ) : (
        <Button
          kind="quiet"
          label={w.reply}
          aria-label={`${w.reply}: ${request.full_name ?? words.hq.unknown}`}
          onClick={() => setOpen(true)}
        />
      )}
    </>
  );
}

function Reply({ id, done, close }: { id: string; done: () => void; close: () => void }) {
  const [answer, setAnswer] = useState('');
  const store = useQueryClient();
  const place = `answer-${id}`;
  const form = useSend(
    () => (answer.trim() ? ({} as Errors) : { [place]: w.noAnswer }),
    async () => {
      await ask(
        api.POST('/api/v1/hq/support/{request_id}/answer', {
          params: { path: { request_id: id } },
          body: { answer },
        }),
      );
      done();
      await store.invalidateQueries({ queryKey: HQ });
    },
  );
  return (
    <form noValidate onSubmit={form.submit}>
      <Problems form={form} />
      <Area
        id={place}
        label={w.answer}
        hint={w.hint}
        maxLength={5000}
        autoFocus
        value={answer}
        onChange={(e) => setAnswer(e.target.value)}
        error={form.errors[place]}
      />
      <div className="flex flex-wrap gap-2">
        <Button type="submit" label={w.send} busy={form.busy} />
        <Button label={words.hq.cancel} kind="quiet" data-sound="back" onClick={close} />
      </div>
    </form>
  );
}
