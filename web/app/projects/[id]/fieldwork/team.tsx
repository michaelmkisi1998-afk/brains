'use client';

import { useQuery, useQueryClient } from '@tanstack/react-query';
import Link from 'next/link';
import { useRouter } from 'next/navigation';
import { useEffect, useRef, useState } from 'react';
import { CELL, ROW, Table } from '@/app/admin/parts';
import { Button, linkLook, Titled, TwoLines } from '@/components/button';
import { type Errors, Field, Problems, useSend } from '@/components/form';
import { Frame } from '@/components/frame';
import { Fault, isMissing, Loading, Missing } from '@/components/states';
import { areaPath } from '@/lib/areas';
import {
  byForm,
  type CountLine,
  fieldApi,
  type Operator,
  recordsKey,
  recordsPath,
  teamKey,
  teamPath,
} from '@/lib/fieldwork';
import { isLook } from '@/lib/look';
import { sameKey } from '@/lib/repeat';
import { showTime, words } from '@/lib/words';
import { DaysPart } from './days';
import { Cell, FieldHead, useForms, useTeam } from './parts';

const w = words.fieldwork;
const t = w.team;

export function TeamPage({ project }: { project: string }) {
  return <Frame>{() => <Desk project={project} />}</Frame>;
}

function Desk({ project }: { project: string }) {
  const looking = isLook(project);
  const [adding, setAdding] = useState(false);
  const team = useTeam(project);
  const forms = useForms(project);
  const counts = useCounts(project);
  if (isMissing(team.error)) return <Missing back={looking ? '/admin/people' : '/home'} />;
  if (!team.data)
    return team.error ? <Fault error={team.error} again={team.refetch} /> : <Loading />;
  const published = forms.data?.filter((one) => one.published_number);
  const titles = Object.fromEntries((published ?? []).map((one) => [one.id, one.title]));
  return (
    <>
      <FieldHead project={project} part="team" help={t.help}>
        {!looking && !adding && (
          <Button
            label={t.add}
            kind={team.data.length ? 'quiet' : 'main'}
            onClick={() => setAdding(true)}
          />
        )}
      </FieldHead>
      {!looking && published?.length === 0 && (
        <div className="mb-6">
          <p className="mb-3">{t.noForms}</p>
          <Link href={areaPath(project, 'loadout')} className={linkLook('quiet')}>
            <TwoLines of={t.toForms} />
          </Link>
        </div>
      )}
      {adding && <AddOperator project={project} close={() => setAdding(false)} />}
      {team.data.length > 0 ? (
        <section aria-labelledby="operators" className="mt-6">
          <h2 id="operators" className="mb-2">
            <Titled of={t.title} />
          </h2>
          <Operators project={project} items={team.data} counts={counts.data} />
        </section>
      ) : (
        !adding && (
          <p>
            {looking ? (
              t.noneThere
            ) : (
              <>
                <strong>{t.none}</strong> {t.noneBody}
              </>
            )}
          </p>
        )
      )}
      {counts.error && !counts.data ? (
        <div className="mt-10">
          <Fault error={counts.error} again={counts.refetch} />
        </div>
      ) : counts.data?.length ? (
        <>
          <FormCounts project={project} counts={byForm(counts.data)} titles={titles} />
          <DaysPart project={project} forms={titles} />
        </>
      ) : (
        counts.data && team.data.length > 0 && <p className="mt-8">{w.counts.none}</p>
      )}
    </>
  );
}

export const useCounts = (project: string) =>
  useQuery({
    queryKey: [...recordsKey(project), 'counts'],
    queryFn: fieldApi(project).counts,
  });

const SIGN = {
  waiting: ['○', 'text-brass'],
  active: ['●', 'text-clear'],
  paused: ['▲', 'text-alert'],
  stood_down: ['■', 'text-dust'],
} as const;
export const OperatorState = ({ of }: { of: Operator['state'] }) => (
  <span className="whitespace-nowrap">
    <span aria-hidden="true" className={SIGN[of][1]}>
      {SIGN[of][0]}{' '}
    </span>
    {t.states[of]}
  </span>
);

function Operators({
  project,
  items,
  counts,
}: {
  project: string;
  items: Operator[];
  /** Not there while they load, or if they could not be asked for. */
  counts?: CountLine[];
}) {
  const c = t.columns;
  return (
    <Table name={t.title[1]} columns={[c.number, c.name, c.state, c.forms, c.waiting, c.last]}>
      {items.map((one) => {
        const mine = counts?.filter((line) => line.operator_id === one.id);
        const waiting = mine?.reduce((sum, line) => sum + line.waiting, 0);
        const given = one.forms.filter((form) => !form.ended_at);
        return (
          <tr key={one.id} className={ROW}>
            <Cell name={c.number}>{one.number}</Cell>
            <td className={CELL}>
              <Link
                href={teamPath(project, one.id)}
                className="-my-2 inline-flex min-h-12 items-center font-semibold"
              >
                {one.name}
              </Link>
            </td>
            <Cell name={c.state}>
              <OperatorState of={one.state} />
            </Cell>
            <td className={CELL}>
              {given.length ? (
                <ul>
                  {given.map((form) => {
                    const got = mine?.find((line) => line.instrument_id === form.instrument_id);
                    return (
                      <li key={form.instrument_id}>
                        {counts
                          ? t.formCount(form.title, got?.received ?? 0, form.target)
                          : form.title}
                      </li>
                    );
                  })}
                </ul>
              ) : (
                t.noForm
              )}
            </td>
            <Cell name={c.waiting}>{waiting ?? '…'}</Cell>
            <Cell name={c.last}>{one.last_sent_at ? showTime(one.last_sent_at) : w.never}</Cell>
          </tr>
        );
      })}
    </Table>
  );
}

function FormCounts({
  project,
  counts,
  titles,
}: {
  project: string;
  counts: CountLine[];
  titles: Record<string, string>;
}) {
  const c = w.counts;
  return (
    <section aria-labelledby="counts" className="mt-10">
      <h2 id="counts" className="mb-2">
        <Titled of={c.title} />
      </h2>
      <Table
        name={c.title[1]}
        columns={[c.form, c.received, c.waiting, c.refused, c.aside, c.last]}
      >
        {counts.map((one) => {
          const title = titles[one.instrument_id] ?? w.unknownForm;
          return (
            <tr key={one.instrument_id} className={ROW}>
              <td className={CELL}>
                <Link
                  href={recordsPath(project, { form: one.instrument_id })}
                  aria-label={c.see(title)}
                  className="-my-2 inline-flex min-h-12 items-center font-semibold"
                >
                  {title}
                </Link>
              </td>
              <Cell name={c.received}>{one.received}</Cell>
              <Cell name={c.waiting}>
                {one.waiting ? (
                  <Link
                    href={recordsPath(project, { form: one.instrument_id, state: 'waiting' })}
                    aria-label={c.decide(one.waiting, title)}
                    className="-my-2 inline-flex min-h-12 min-w-12 items-center"
                  >
                    {one.waiting}
                  </Link>
                ) : (
                  0
                )}
              </Cell>
              <Cell name={c.refused}>{one.refused_consent}</Cell>
              <Cell name={c.aside}>{one.set_aside}</Cell>
              <Cell name={c.last}>{showTime(one.last_received_at)}</Cell>
            </tr>
          );
        })}
      </Table>
      <p className="mt-2 text-small text-dust">{c.note}</p>
    </section>
  );
}

function AddOperator({ project, close }: { project: string; close: () => void }) {
  const router = useRouter();
  const store = useQueryClient();
  const [name, setName] = useState('');
  const [keyFor] = useState(sameKey);
  const head = useRef<HTMLHeadingElement>(null);
  useEffect(() => head.current?.focus(), []);
  const form = useSend(
    (): Errors => (name.trim() ? {} : { 'operator-name': t.noName }),
    async () => {
      const body = name.trim();
      const made = await fieldApi(project).add(body, keyFor(body));
      store.invalidateQueries({ queryKey: teamKey(project) });
      router.push(teamPath(project, made.id));
    },
  );
  return (
    <form
      noValidate
      onSubmit={form.submit}
      aria-labelledby="add-operator"
      className="mb-6 max-w-2xl border-t-[3px] border-brass bg-panel p-4 sm:p-6"
    >
      <h2 id="add-operator" ref={head} tabIndex={-1} className="mb-4 outline-none">
        <Titled of={t.add} />
      </h2>
      <Problems form={form} />
      <Field
        id="operator-name"
        label={t.name}
        hint={t.nameHint}
        maxLength={200}
        autoComplete="off"
        value={name}
        onChange={(e) => setName(e.target.value)}
        error={form.errors['operator-name']}
      />
      <div className="flex flex-wrap gap-2">
        <Button kind="quiet" label={w.cancel} data-sound="back" onClick={close} />
        <Button type="submit" label={t.addGo} busy={form.busy} />
      </div>
    </form>
  );
}
