'use client';

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import Link from 'next/link';
import { useState } from 'react';
import { Button } from '@/components/button';
import { type Errors, Field, isEmail, Problems, useSend } from '@/components/form';
import { Fault, Loading } from '@/components/states';
import { api, ask } from '@/lib/api';
import { HQ } from '@/lib/hq';
import { showDate, words } from '@/lib/words';
import { Head, useSaid } from '../parts';
import { useSwitches } from '../switches/use-switches';

const w = words.hq.invitations;
const KEY = [...HQ, 'invitations'];

export function Invitations() {
  const [email, setEmail] = useState('');
  const { say, shown } = useSaid();
  const store = useQueryClient();
  const switches = useSwitches().data;
  const { data, error, refetch } = useQuery({
    queryKey: KEY,
    queryFn: () => ask(api.GET('/api/v1/hq/invitations')),
  });
  const form = useSend(
    () => (isEmail(email) ? ({} as Errors) : { email: words.missing.email }),
    async () => {
      const typed = email.trim();
      store.setQueryData(
        KEY,
        await ask(api.POST('/api/v1/hq/invitations', { body: { email: typed } })),
      );
      setEmail('');
      say(w.added(typed));
    },
  );
  const back = useMutation({
    mutationFn: ({ id }: { id: string; email: string }) =>
      ask(
        api.DELETE('/api/v1/hq/invitations/{invitation_id}', {
          params: { path: { invitation_id: id } },
        }),
      ),
    onSuccess: (list, one) => {
      store.setQueryData(KEY, list);
      say(w.gone(one.email));
    },
    onError: (problem) => {
      refetch();
      say(problem.message, { bad: true });
    },
  });
  return (
    <>
      <Head of="/admin/invitations">{w.line}</Head>
      {switches && (
        <p className="mb-6">
          {w.joinIs}{' '}
          <Link href="/admin/switches">
            {words.hq.switches.new_accounts.states[switches.new_accounts]}
          </Link>
        </p>
      )}
      {shown}
      <form noValidate onSubmit={form.submit} className="max-w-md">
        <Problems form={form} />
        <Field
          id="email"
          type="email"
          label={w.email}
          autoComplete="off"
          value={email}
          onChange={(e) => setEmail(e.target.value)}
          error={form.errors.email}
        />
        <Button type="submit" label={w.add} busy={form.busy} />
      </form>
      {error ? <Fault error={error} again={refetch} /> : !data && <Loading />}
      {data?.items.length === 0 && <p className="mt-6">{w.none}</p>}
      {!!data?.items.length && (
        <ul className="mt-6 max-w-2xl border-t border-raised">
          {data.items.map((one) => (
            <li
              key={one.id}
              className="flex flex-wrap items-center justify-between gap-x-6 gap-y-1 border-b border-raised px-3 py-2"
            >
              <span className="min-w-0">
                <span className="block break-all">{one.email}</span>
                <span className="text-small text-dust">
                  {w.since} {showDate(one.created_at)}
                </span>
              </span>
              <Button
                kind="quiet"
                label={w.back}
                aria-label={`${w.back}: ${one.email}`}
                busy={back.isPending && back.variables.id === one.id}
                onClick={() => back.mutate(one)}
              />
            </li>
          ))}
        </ul>
      )}
    </>
  );
}
