'use client';

import Link from 'next/link';
import { Button } from '@/components/button';
import { Field } from '@/components/form';
import { api, ask } from '@/lib/api';
import type { PersonLine } from '@/lib/hq';
import { showDate, showTime, words } from '@/lib/words';
import { CELL, Filter, Head, ROW, Table, useKept, useList, useSettled } from '../parts';

const w = words.hq.people;
type Status = keyof typeof w.filters;
type Kind = keyof typeof w.kinds;

export function People() {
  const [typed, setTyped] = useKept<string>('search', '');
  const [status, setStatus] = useKept<Status>('status', '');
  const [kind, setKind] = useKept<Kind>('kind', '');
  const search = useSettled(typed.trim());
  const { rows, more, instead } = useList(['people', search, status, kind], (cursor) =>
    ask(
      api.GET('/api/v1/hq/people', {
        params: { query: { search, status: status || undefined, kind: kind || undefined, cursor } },
      }),
    ),
  );
  return (
    <>
      <Head of="/admin/people" />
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
          <Filter label={w.show} options={w.filters} value={status} change={setStatus} />
        </div>
        <div className="mb-4">
          <Filter label={w.kind} options={w.kinds} value={kind} change={setKind} />
        </div>
      </search>
      {instead}
      {rows?.length === 0 && (
        <div role="status">
          <p className="mb-3">{search ? words.hq.nothing(search) : words.hq.nothingHere}</p>
          {(search || status || kind) && (
            <Button
              label={words.hq.clear}
              kind="quiet"
              onClick={() => {
                setTyped('');
                setStatus('');
                setKind('');
              }}
            />
          )}
        </div>
      )}
      {!!rows?.length && (
        <Table
          name={words.hq.parts['/admin/people'][1]}
          columns={[w.name, w.email, w.status, w.joined, w.seen]}
        >
          {rows.map((row) => (
            <Row key={row.id} row={row} />
          ))}
        </Table>
      )}
      {more}
    </>
  );
}

function Row({ row }: { row: PersonLine }) {
  return (
    <tr className={ROW}>
      <td className={CELL}>
        <Link
          href={`/admin/people/${row.id}`}
          className="-my-2 inline-flex min-h-12 items-center font-semibold"
        >
          {row.full_name ?? words.hq.unknown}
        </Link>
      </td>
      <td className={CELL}>
        {row.kind === 'operator' ? (
          <>
            {w.operator[0]}
            <span className="block text-small text-dust">
              {row.study ? w.study(row.study.title) : w.operator[1]}
            </span>
          </>
        ) : (
          <span className="break-all">{row.email}</span>
        )}
      </td>
      <td className={CELL}>
        <Standing person={row} />
      </td>
      <td className={`${CELL} tabular-nums`}>
        <span className="text-dust md:hidden">{w.joined}: </span>
        {showDate(row.created_at)}
      </td>
      <td className={`${CELL} tabular-nums`}>
        <span className="text-dust md:hidden">{w.seen}: </span>
        {row.last_seen_at ? showTime(row.last_seen_at) : w.never}
      </td>
    </tr>
  );
}

const SIGN = { active: '✓', banned: '▲', removed: '○', closed: '○' };
const COLOUR = {
  active: 'text-clear',
  banned: 'text-alert',
  removed: 'text-dust',
  closed: 'text-dust',
};

/** In use, banned or removed, and whether they help to run BRAINS. */
export function Standing({ person }: { person: PersonLine }) {
  const role = person.is_owner ? w.roles.owner : person.is_admin ? w.roles.admin : '';
  return (
    <>
      <span aria-hidden="true" className={COLOUR[person.status]}>
        {SIGN[person.status]}{' '}
      </span>
      {w.statuses[person.status]}
      {role && ` · ${role}`}
    </>
  );
}
