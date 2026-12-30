'use client';

import { useQuery, useQueryClient } from '@tanstack/react-query';
import Link from 'next/link';
import { useState } from 'react';
import { Notice } from '@/components/area-head';
import { Button, Titled } from '@/components/button';
import { type Errors, Field } from '@/components/form';
import { useMe } from '@/components/frame';
import { Fault, Loading } from '@/components/states';
import { api, ask } from '@/lib/api';
import { type AiUse, dollarsFrom, HQ, showMoney } from '@/lib/hq';
import { showDate, words } from '@/lib/words';
import { Confirm } from '../confirm';
import { CELL, Head, ROW, Table, useSaid } from '../parts';
import { useSwitches } from '../switches/use-switches';

const w = words.hq.supply;
type Scope = 'app' | 'account';

export function Supply() {
  const { data: me } = useMe();
  const { say, shown } = useSaid();
  const [change, setChange] = useState<Scope>();
  const switches = useSwitches();
  const { data, error, refetch } = useQuery({
    queryKey: [...HQ, 'ai'],
    queryFn: () => ask(api.GET('/api/v1/hq/ai')),
    refetchInterval: 30_000,
  });
  if (!data) {
    return (
      <>
        <Head of="/admin/supply" />
        {error ? <Fault error={error} again={refetch} /> : <Loading />}
      </>
    );
  }
  const owner = !!me?.is_owner;
  const limits = { app: data.app_limit_usd, account: data.account_limit_usd };
  const on = switches.data?.ai;
  return (
    <>
      <Head of="/admin/supply">{w.line}</Head>
      {shown}
      <section>
        <h2>
          <Titled of={w.month} />
        </h2>
        <p className="mt-1 mb-3 text-heading tabular-nums">
          {w.spent(showMoney(data.spent_usd), showMoney(data.app_limit_usd))}
        </p>
        <Warning use={data} />
      </section>

      <section className="mt-8">
        <h2>
          <Titled of={w.limits} />
        </h2>
        {!owner && <p className="mt-1">{words.hq.ownerOnly}</p>}
        <ul className="mt-2 max-w-2xl border-t border-raised">
          {(['app', 'account'] as const).map((scope) => (
            <li
              key={scope}
              className="flex flex-wrap items-center justify-between gap-x-6 gap-y-2 border-b border-raised px-3 py-3"
            >
              <p>
                {w[scope]}: <strong className="tabular-nums">{showMoney(limits[scope])}</strong>
              </p>
              {owner && (
                <Button
                  kind="quiet"
                  label={w.change}
                  aria-label={`${w.change}: ${w[scope]}`}
                  onClick={() => setChange(scope)}
                />
              )}
            </li>
          ))}
        </ul>
      </section>

      <section className="mt-8">
        <h2>
          <Titled of={w.stop} />
        </h2>
        {on !== undefined && (
          <p className="mt-1">
            <span aria-hidden="true" className={on ? 'text-clear' : 'text-alert'}>
              {on ? '●' : '▲'}{' '}
            </span>
            {on ? w.isOn : w.isOff}{' '}
            <Link href="/admin/switches" className="inline-flex min-h-12 items-center">
              {w.toSwitch}
            </Link>
          </p>
        )}
      </section>

      {data.days.length ? (
        <>
          <Use
            title={w.days}
            first={w.day}
            rows={data.days.map((one) => ({ ...one, name: showDate(one.day) }))}
          />
          <Use
            title={w.tasks}
            first={w.task}
            rows={[...data.tasks]
              .sort((a, b) => b.usd - a.usd)
              .map((one) => ({ ...one, name: w.names[one.task] ?? one.task }))}
          />
        </>
      ) : (
        <p className="mt-8">{w.none}</p>
      )}
      {change && (
        <AskLimit
          scope={change}
          now={limits[change]}
          done={() => say(w.saved)}
          close={() => setChange(undefined)}
        />
      )}
    </>
  );
}

function Warning({ use }: { use: AiUse }) {
  const says =
    !use.app_limit_usd || !use.account_limit_usd
      ? w.unset
      : use.spent_usd >= use.app_limit_usd
        ? w.full
        : use.near_limit
          ? w.near
          : undefined;
  if (!says) return null;
  return (
    <Notice role="status">
      <span aria-hidden="true" className="text-brass">
        ▲{' '}
      </span>
      {says}
    </Notice>
  );
}

/** A table whose bars only repeat the cost beside them. */
function Use({
  title,
  first,
  rows,
}: {
  title: readonly [string, string];
  first: string;
  rows: { name: string; usd: number; calls: number }[];
}) {
  const most = Math.max(...rows.map((one) => one.usd), 0.01);
  return (
    <section className="mt-8">
      <h2 className="mb-2">
        <Titled of={title} />
      </h2>
      <Table name={title.join(', ')} columns={[first, w.calls, w.cost]}>
        {rows.map(({ name, usd, calls }) => (
          <tr key={name} className={ROW}>
            <th scope="row" className={`${CELL} font-normal`}>
              {name}
            </th>
            <td className={`${CELL} tabular-nums`}>
              <span className="text-dust md:hidden">{w.calls}: </span>
              {calls}
            </td>
            <td className={`${CELL} md:w-1/2`}>
              <span className="text-dust md:hidden">{w.cost}: </span>
              <span className="tabular-nums">{showMoney(usd)}</span>
              <span aria-hidden="true" className="mt-1 block h-2 bg-raised">
                <span className="block h-2 bg-brass" style={{ width: `${(usd / most) * 100}%` }} />
              </span>
            </td>
          </tr>
        ))}
      </Table>
    </section>
  );
}

function AskLimit({
  scope,
  now,
  done,
  close,
}: {
  scope: Scope;
  now: number;
  done: () => void;
  close: () => void;
}) {
  const [text, setText] = useState(String(now));
  const store = useQueryClient();
  const usd = dollarsFrom(text);
  return (
    <Confirm
      title={w.ask[scope]}
      body={w.effect[scope]}
      button={w.save}
      check={(): Errors => (usd >= 0 && usd <= 100_000 ? {} : { usd: w.amountWrong })}
      send={async (code) => {
        await ask(api.PUT('/api/v1/hq/ai/limit', { body: { code, scope, usd } }));
        await store.invalidateQueries({ queryKey: HQ });
      }}
      done={done}
      close={close}
    >
      {(form) => (
        <Field
          id="usd"
          label={w.amount}
          hint={w.amountHint}
          inputMode="decimal"
          autoComplete="off"
          value={text}
          onChange={(e) => setText(e.target.value)}
          error={form.errors.usd}
        />
      )}
    </Confirm>
  );
}
