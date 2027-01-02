'use client';

import { useInfiniteQuery } from '@tanstack/react-query';
import Link from 'next/link';
import { CELL, ROW, Table, useKept } from '@/app/admin/parts';
import { Button } from '@/components/button';
import { Choice } from '@/components/form';
import { Frame } from '@/components/frame';
import { Fault, isMissing, Loading, Missing } from '@/components/states';
import {
  fieldApi,
  type RecordLine,
  recordName,
  recordPath,
  recordsKey,
  type StateFilter,
  teamPath,
} from '@/lib/fieldwork';
import { showTime, words } from '@/lib/words';
import { Cell, FieldHead, StateTag, useForms, useTeam } from '../parts';

const w = words.fieldwork;
const r = w.records;

export function RecordsPage({ project }: { project: string }) {
  return <Frame>{() => <Desk project={project} />}</Frame>;
}

function Desk({ project }: { project: string }) {
  const [form, setForm] = useKept<string>('form', '');
  const [operator, setOperator] = useKept<string>('operator', '');
  const [state, setState] = useKept<StateFilter | ''>('state', '');
  const forms = useForms(project);
  const team = useTeam(project);
  const filters = {
    form: form || undefined,
    operator: operator || undefined,
    state: state || undefined,
  };
  const list = useInfiniteQuery({
    queryKey: [...recordsKey(project), 'list', filters],
    queryFn: ({ pageParam }) => fieldApi(project).records({ ...filters, cursor: pageParam }),
    initialPageParam: undefined as string | undefined,
    getNextPageParam: (last) => last.next ?? undefined,
    // The old rows stay while others are asked for, so that the page does not jump.
    placeholderData: (old) => old,
  });
  const filtered = !!(form || operator || state);
  if (isMissing(list.error) && !filtered) {
    return <Missing back={teamPath(project)} label={words.areas.names.deployment[1]} />;
  }
  const published = forms.data?.filter((one) => one.published_number) ?? [];
  const titles = Object.fromEntries(published.map((one) => [one.id, one.title]));
  const people = Object.fromEntries((team.data ?? []).map((one) => [one.id, one.name]));
  const rows = list.data?.pages.flatMap((page) => page.items);
  const filter = <T extends string>(
    name: 'form' | 'operator' | 'state',
    options: Record<string, string>,
    value: T,
    change: (value: T) => void,
  ) => (
    <div className="min-w-0 flex-1 basis-48">
      <Choice
        id={`filter-${name}`}
        label={<span className="font-semibold">{r[name]}</span>}
        empty={r.every[name]}
        options={options}
        value={value}
        onChange={(e) => change(e.target.value as T)}
      />
    </div>
  );
  return (
    <>
      <FieldHead project={project} part="records" help={r.help} />
      <search className="flex max-w-4xl flex-wrap gap-x-4">
        {filter('form', titles, form, setForm)}
        {filter('operator', people, operator, setOperator)}
        {filter('state', { waiting: r.waiting, ...w.states }, state, setState)}
      </search>
      {!rows && (list.error ? <Fault error={list.error} again={list.refetch} /> : <Loading />)}
      {rows?.length === 0 && (
        <div role="status">
          <p className="mb-3">{filtered ? r.nothing : r.none}</p>
          {filtered && (
            <Button
              kind="quiet"
              label={r.clear}
              onClick={() => {
                setForm('');
                setOperator('');
                setState('');
              }}
            />
          )}
        </div>
      )}
      {!!rows?.length && (
        <div className={list.isPlaceholderData ? 'opacity-60' : ''}>
          <Table name={r.list} columns={[r.name, r.state, r.marks, r.form, r.operator, r.received]}>
            {rows.map((row) => (
              <Row
                key={row.id}
                project={project}
                row={row}
                form={titles[row.instrument_id] ?? w.unknownForm}
                operator={people[row.operator_id] ?? w.unknownOperator}
              />
            ))}
          </Table>
        </div>
      )}
      {rows && list.isFetchNextPageError && (
        <div className="mt-4">
          <Fault error={list.error} again={list.fetchNextPage} />
        </div>
      )}
      {list.hasNextPage && !list.isFetchNextPageError && (
        <Button
          kind="quiet"
          label={r.more}
          className="mt-4"
          busy={list.isFetchingNextPage}
          onClick={() => list.fetchNextPage()}
        />
      )}
    </>
  );
}

function Row({
  project,
  row,
  form,
  operator,
}: {
  project: string;
  row: RecordLine;
  form: string;
  operator: string;
}) {
  const marks = [
    row.consent === false && r.refused,
    row.faults > 0 && r.faults(row.faults),
    row.late && r.late,
    row.same_number && r.same,
    row.copy_of && r.copy,
  ].filter(Boolean);
  return (
    <tr className={ROW}>
      <td className={CELL}>
        <Link
          href={recordPath(project, row.id)}
          className="-my-2 inline-flex min-h-12 items-center font-semibold"
        >
          {recordName(row)}
        </Link>
      </td>
      <Cell name={r.state}>
        <StateTag of={row.state} />
      </Cell>
      <td className={`${CELL} ${marks.length ? '' : 'max-md:hidden'}`}>{marks.join('. ')}</td>
      <Cell name={r.form}>{w.formVersion(form, row.number)}</Cell>
      <Cell name={r.operator}>{operator}</Cell>
      <Cell name={r.received}>{showTime(row.received_at)}</Cell>
    </tr>
  );
}
