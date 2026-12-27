'use client';

import { useInfiniteQuery, useQueryClient } from '@tanstack/react-query';
import Link from 'next/link';
import { useState } from 'react';
import { CodeField } from '@/app/account/account';
import { Button } from '@/components/button';
import { type Errors, Problems, useSend } from '@/components/form';
import { Frame } from '@/components/frame';
import { Fault, Loading } from '@/components/states';
import { api, ask, type LoginRecord, type Me } from '@/lib/api';
import { describeDevice } from '@/lib/device';
import { showTime, words } from '@/lib/words';

const w = words.hq;

export function Hq() {
  return (
    <Frame>
      {(me) =>
        me.is_admin ? (
          <>
            <h1>{w.title}</h1>
            <p className="mb-8 text-dust">{w.line}</p>
            {me.hq_open ? <Logins /> : <Door me={me} />}
          </>
        ) : (
          <>
            <h1>{words.errors.missingTitle}</h1>
            <p className="mb-4">{words.errors.missing}</p>
            <Link href="/home">{words.errors.home}</Link>
          </>
        )
      }
    </Frame>
  );
}

function Door({ me }: { me: Me }) {
  const [code, setCode] = useState('');
  const store = useQueryClient();
  const form = useSend(
    () => (code.trim().length >= 6 ? ({} as Errors) : { code: words.missing.code }),
    async () => {
      await ask(api.POST('/api/v1/auth/two-step/enter', { body: { code } }));
      await store.invalidateQueries({ queryKey: ['me'] });
    },
  );
  if (!me.two_step_on) {
    return (
      <p>
        {w.off} <Link href="/account">{words.account.twoStep[0]}</Link>
      </p>
    );
  }
  return (
    <form noValidate onSubmit={form.submit} className="max-w-sm">
      <h2 className="mb-4">{w.code[1]}</h2>
      <Problems form={form} />
      <CodeField
        value={code}
        change={setCode}
        recheck={form.recheck}
        error={form.errors.code}
        hint={words.hints.recovery}
      />
      <Button type="submit" label={w.open} busy={form.busy} />
    </form>
  );
}

function Logins() {
  const list = useInfiniteQuery({
    queryKey: ['hq', 'logins'],
    queryFn: ({ pageParam }) =>
      ask(api.GET('/api/v1/hq/logins', { params: { query: { cursor: pageParam } } })),
    initialPageParam: undefined as string | undefined,
    getNextPageParam: (last) => last.next ?? undefined,
    refetchInterval: 10_000,
  });
  const rows = list.data?.pages.flatMap((p) => p.items) ?? [];
  if (!list.data)
    return list.error ? <Fault error={list.error} again={list.refetch} /> : <Loading />;
  return (
    <section>
      <h2>{w.logins[0]}</h2>
      <p className="mb-4 text-dust">{w.logins[1]}</p>
      {/* biome-ignore lint/a11y/noNoninteractiveTabindex: it scrolls, so the keyboard must reach it. */}
      <section aria-label={w.logins[0]} tabIndex={0} className="overflow-x-auto">
        <table className="wrap-break-word w-full border-collapse text-left max-md:block">
          <thead className="max-md:sr-only">
            <tr className="border-b border-line text-small text-dust">
              {[w.when, w.who, w.result, w.device, w.address].map((title) => (
                <th key={title} scope="col" className="px-3 py-2 font-normal">
                  {title}
                </th>
              ))}
            </tr>
          </thead>
          <tbody className="max-md:block">
            {rows.map((row) => (
              <Login key={row.id} row={row} />
            ))}
          </tbody>
        </table>
      </section>
      {list.hasNextPage && (
        <Button
          label={words.home.more}
          kind="quiet"
          busy={list.isFetchingNextPage}
          onClick={() => list.fetchNextPage()}
          className="mt-4"
        />
      )}
    </section>
  );
}

const GOOD = new Set(['signed_in', 'right_code', 'password_reset']);

function Login({ row }: { row: LoginRecord }) {
  const good = GOOD.has(row.result);
  const cell = 'px-3 py-2 align-top max-md:block max-md:py-0.5';
  return (
    <tr className="border-b border-raised max-md:block max-md:py-2">
      <td className={`${cell} whitespace-nowrap tabular-nums`}>{showTime(row.created_at)}</td>
      <td className={`${cell} break-all`}>{row.typed_email ?? w.unknown}</td>
      <td className={cell}>
        <span aria-hidden="true" className={good ? 'text-clear' : 'text-alert'}>
          {good ? '✓ ' : '▲ '}
        </span>
        {w.results[row.result] ?? row.result}
      </td>
      <td className={cell}>{describeDevice(row.user_agent) ?? w.unknown}</td>
      <td className={`${cell} break-all`}>{row.address ?? w.unknown}</td>
    </tr>
  );
}
