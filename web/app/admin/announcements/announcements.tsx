'use client';

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useState } from 'react';
import { Button } from '@/components/button';
import { Area, type Errors, Problems, useSend } from '@/components/form';
import { Fault, Loading } from '@/components/states';
import { api, ask } from '@/lib/api';
import { HQ } from '@/lib/hq';
import { showTime, words } from '@/lib/words';
import { Confirm } from '../confirm';
import { Head, useSaid } from '../parts';
import { useSummary } from '../summary';

const w = words.hq.announcements;
const KEY = [...HQ, 'announcements'];

export function Broadcast() {
  const [text, setText] = useState('');
  const [asked, setAsked] = useState(false);
  const { say, shown } = useSaid();
  const store = useQueryClient();
  const people = useSummary().data?.researchers;
  const { data, error, refetch } = useQuery({
    queryKey: KEY,
    queryFn: () => ask(api.GET('/api/v1/hq/announcements')),
  });
  const form = useSend(
    () => (text.trim() ? ({} as Errors) : { text: w.noText }),
    async () => setAsked(true),
  );
  const refresh = () =>
    Promise.all([HQ, ['announcements']].map((queryKey) => store.invalidateQueries({ queryKey })));
  const end = useMutation({
    mutationFn: (id: string) =>
      ask(
        api.POST('/api/v1/hq/announcements/{announcement_id}/end', {
          params: { path: { announcement_id: id } },
        }),
      ),
    onSuccess: () => say(w.endedNow),
    onError: (problem) => say(problem.message, { bad: true }),
    onSettled: refresh,
  });
  return (
    <>
      <Head of="/admin/announcements">{w.line}</Head>
      {shown}
      <form noValidate onSubmit={form.submit} className="max-w-2xl">
        <Problems form={form} />
        <Area
          id="text"
          label={w.text}
          maxLength={1000}
          value={text}
          onChange={(e) => setText(e.target.value)}
          error={form.errors.text}
        />
        <Button type="submit" label={w.send} />
      </form>
      {error ? <Fault error={error} again={refetch} /> : !data && <Loading />}
      {data?.items.length === 0 && <p className="mt-6">{w.none}</p>}
      {!!data?.items.length && (
        <ul className="mt-6 max-w-4xl border-t border-raised">
          {data.items.map((one) => (
            <li
              key={one.id}
              className="flex flex-wrap items-start justify-between gap-x-6 gap-y-2 border-b border-raised py-3"
            >
              <div className="min-w-0 flex-1 basis-60">
                <p className="whitespace-pre-line">{one.text}</p>
                <p className="text-small text-dust">
                  <span aria-hidden="true">{one.ended_at ? '○' : '●'} </span>
                  {one.ended_at ? w.ended(showTime(one.ended_at)) : w.now} ·{' '}
                  {showTime(one.created_at)}
                </p>
              </div>
              {!one.ended_at && (
                <Button
                  kind="quiet"
                  label={w.end}
                  aria-label={`${w.end}: ${one.text.slice(0, 60)}`}
                  busy={end.isPending && end.variables === one.id}
                  onClick={() => end.mutate(one.id)}
                />
              )}
            </li>
          ))}
        </ul>
      )}
      {asked && (
        <Confirm
          title={w.ask}
          body={`${people === undefined ? w.line : w.effect(people)}\n\n${text.trim()}`}
          button={w.button}
          send={async (code) => {
            await ask(api.POST('/api/v1/hq/announcements', { body: { code, text } }));
            await refresh();
          }}
          done={() => {
            setText('');
            say(w.sent);
          }}
          close={() => setAsked(false)}
        />
      )}
    </>
  );
}
