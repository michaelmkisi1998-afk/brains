'use client';

import Link from 'next/link';
import { Field } from '@/components/form';
import { api, ask } from '@/lib/api';
import { describeDevice } from '@/lib/device';
import type { Login } from '@/lib/hq';
import { showTime, words } from '@/lib/words';
import { CELL, Filter, Head, ROW, Table, useKept, useList, useSettled } from '../parts';

const w = words.hq.logins;
type Which = keyof typeof w.which;

export function EveryLogin() {
  const [typed, setTyped] = useKept<string>('search', '');
  const [which, setWhich] = useKept<Which>('which', 'all');
  const search = useSettled(typed.trim());
  return (
    <>
      <Head of="/admin/logins">{w.fresh}</Head>
      <search className="mb-4 flex flex-wrap items-start gap-x-8">
        <div className="min-w-0 max-w-sm flex-1 basis-60">
          <Field
            id="search"
            type="search"
            label={words.hq.search}
            hint={words.hq.searchHint}
            maxLength={200}
            autoComplete="off"
            value={typed}
            onChange={(e) => setTyped(e.target.value)}
          />
        </div>
        <div className="mb-4">
          <Filter label={w.show} options={w.which} value={which} change={setWhich} />
        </div>
      </search>
      {which === 'now' && <p className="mb-4 text-dust">{w.nowHint}</p>}
      <Logins search={search} which={which} />
    </>
  );
}

/** Every try to sign in, of everyone or of one person. */
export function Logins({
  search = '',
  which = 'all',
  person,
}: {
  search?: string;
  which?: Which;
  person?: string;
}) {
  const { rows, more, instead } = useList(
    ['logins', search, which, person],
    (cursor) =>
      ask(
        api.GET('/api/v1/hq/logins', {
          params: { query: { search, which, person_id: person, cursor } },
        }),
      ),
    10_000,
  );
  if (instead) return instead;
  if (!rows?.length) {
    return <p role="status">{search ? words.hq.nothing(search) : words.hq.nothingHere}</p>;
  }
  const columns: string[] = [w.when, ...(person ? [] : [w.who]), w.result, w.device, w.address];
  if (which === 'now') columns.push(w.seen);
  return (
    <>
      <Table name={words.hq.parts['/admin/logins'][0]} columns={columns}>
        {rows.map((row) => (
          <Row key={row.id} row={row} named={!person} now={which === 'now'} />
        ))}
      </Table>
      {more}
    </>
  );
}

const GOOD = new Set(['signed_in', 'right_code', 'right_password', 'password_reset']);

function Row({ row, named, now }: { row: Login; named: boolean; now: boolean }) {
  const good = GOOD.has(row.result);
  return (
    <tr className={ROW}>
      <td className={`${CELL} whitespace-nowrap tabular-nums`}>{showTime(row.created_at)}</td>
      {named && (
        <td className={CELL}>
          {row.user_id ? (
            <Link
              href={`/admin/people/${row.user_id}`}
              className="-my-2 inline-flex min-h-12 items-center font-semibold"
            >
              {row.full_name ?? words.hq.unknown}
            </Link>
          ) : (
            <span className="text-dust">{w.noAccount}</span>
          )}
          <span className="block text-small break-all">{row.typed_email}</span>
        </td>
      )}
      <td className={CELL}>
        <span aria-hidden="true" className={good ? 'text-clear' : 'text-alert'}>
          {good ? '✓ ' : '▲ '}
        </span>
        {w.results[row.result] ?? row.result}
      </td>
      <td className={CELL}>{describeDevice(row.user_agent) ?? words.hq.unknown}</td>
      <td className={`${CELL} break-all`}>{row.address ?? words.hq.unknown}</td>
      {now && (
        <td className={`${CELL} whitespace-nowrap tabular-nums`}>
          {row.last_seen_at ? showTime(row.last_seen_at) : words.hq.unknown}
        </td>
      )}
    </tr>
  );
}
