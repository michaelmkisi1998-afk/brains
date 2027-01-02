'use client';

import { type UseQueryResult, useQuery, useQueryClient } from '@tanstack/react-query';
import Link from 'next/link';
import { type ReactNode, useState } from 'react';
import { Brief } from '@/components/area-head';
import { Button, Titled } from '@/components/button';
import { Area, Choice, type Errors, Problems, useSend } from '@/components/form';
import { Frame } from '@/components/frame';
import { useSaid } from '@/components/said';
import { Fault, isMissing, Loading, Missing } from '@/components/states';
import { Refusal } from '@/lib/api';
import {
  type FieldRecord,
  fieldApi,
  hasHidden,
  linesOf,
  namesOf,
  type Pair,
  pairs,
  recordKey,
  recordPath,
  recordsKey,
  recordsPath,
} from '@/lib/fieldwork';
import { isLook } from '@/lib/look';
import { showTime, words } from '@/lib/words';
import { StateTag, useForms, useTeam, useVersion } from '../../../parts';
import { Answer } from '../../answers';
import { NamesBox, useNames } from '../../names';

const w = words.fieldwork.compare;

export function ComparePage(props: { project: string; id: string }) {
  return <Frame>{() => <Desk {...props} />}</Frame>;
}

const useRecord = (project: string, id = ''): UseQueryResult<FieldRecord> =>
  useQuery({
    queryKey: recordKey(project, id),
    queryFn: () => fieldApi(project).record(id),
    enabled: !!id,
  });

function Desk({ project, id }: { project: string; id: string }) {
  const [chosen, setChosen] = useState<{ left?: string; right?: string }>({});
  const { say, shown } = useSaid();
  const asked = useRecord(project, id);
  const copies = asked.data?.copies ?? [];
  const left = useRecord(project, chosen.left ?? copies[0]);
  const right = useRecord(project, chosen.right ?? copies.at(-1));
  const forms = [
    useVersion(project, left.data?.instrument_id, left.data?.number),
    useVersion(project, right.data?.instrument_id, right.data?.number),
  ] as const;
  const back = recordPath(project, id);
  const all = [asked, left, right, ...forms];
  const failed = all.find((one) => one.error && !one.data);
  if (failed && isMissing(failed.error))
    return <Missing back={recordsPath(project)} label={words.fieldwork.record.back} />;
  if (failed) return <Fault error={failed.error} again={() => failed.refetch()} />;
  if (!asked.data) return <Loading />;
  const head = (
    <>
      <Link href={back} className="inline-flex min-h-11 items-center">
        {w.back}
      </Link>
      <h1>{w.title[0]}</h1>
      <p className="mb-4 text-dust">{w.title[1]}</p>
    </>
  );
  if (!copies.length) {
    return (
      <>
        {head}
        <p>{w.single}</p>
      </>
    );
  }
  const [one, other] = [forms[0].data?.definition, forms[1].data?.definition];
  const decided = (kept: string) => {
    // The copy that now counts is on the screen, whichever two were compared.
    if (kept !== left.data?.id && kept !== right.data?.id)
      setChosen((now) => ({ ...now, left: kept }));
    say(w.done);
  };
  const options = (but: string | undefined) =>
    Object.fromEntries(copies.flatMap((c, n) => (c === but ? [] : [[c, w.copy(n + 1)]])));
  return (
    <>
      {head}
      {!isLook(project) && <Brief>{w.help}</Brief>}
      {shown}
      {copies.length > 2 && (
        <div className="flex max-w-2xl flex-wrap gap-x-6">
          {(['left', 'right'] as const).map((side) => {
            const [mine, others] = side === 'left' ? [left, right] : [right, left];
            return (
              <div key={side} className="min-w-0 flex-1 basis-40">
                <Choice
                  id={side}
                  label={<span className="font-semibold">{w[side]}</span>}
                  options={options(others.data?.id)}
                  value={mine.data?.id}
                  onChange={(e) => setChosen((now) => ({ ...now, [side]: e.target.value }))}
                />
              </div>
            );
          })}
        </div>
      )}
      {left.data && right.data && one && other ? (
        <Beside
          project={project}
          copies={copies}
          sides={[left.data, right.data]}
          definitions={[one, other]}
        />
      ) : (
        <Loading />
      )}
      {!isLook(project) && <Choose project={project} id={id} copies={copies} done={decided} />}
    </>
  );
}

type Two<T> = readonly [T, T];

function Beside({
  project,
  copies,
  sides,
  definitions,
}: {
  project: string;
  copies: string[];
  sides: Two<FieldRecord>;
  definitions: Two<Parameters<typeof linesOf>[0]>;
}) {
  const looking = isLook(project);
  const [only, setOnly] = useState(false);
  const team = useTeam(project);
  const forms = useForms(project);
  const names = useNames(project, [sides[0].id, sides[1].id]);
  const opened = (n: 0 | 1) => names.found?.[sides[n].id];
  const lines = (n: 0 | 1) => {
    const [found, record] = [opened(n), sides[n]];
    // Without a yes, nothing at all was kept.
    const kept =
      record.consent === true || (record.consent === null && !definitions[n].requires_consent);
    return kept
      ? linesOf(definitions[n], record.answers, found && namesOf(found), record.closed)
      : [];
  };
  const [mine, theirs] = [lines(0), lines(1)];
  const found = pairs(mine, theirs);
  const hidden = hasHidden(mine) || hasHidden(theirs);
  const title = (one: FieldRecord) => w.copy(copies.indexOf(one.id) + 1);
  const time = (iso: string | null) => (iso ? showTime(iso) : words.fieldwork.record.noTime);
  const people = new Map(team.data?.map((one) => [one.id, one.name]));
  const form = forms.data?.find((one) => one.id === sides[0].instrument_id)?.title;
  const r = words.fieldwork.record;
  const fact = (
    name: string,
    show: (one: FieldRecord) => ReactNode,
    raw: (one: FieldRecord) => unknown,
  ) => ({
    name,
    shown: [show(sides[0]), show(sides[1])] as Two<ReactNode>,
    differs: raw(sides[0]) !== raw(sides[1]),
  });
  const facts = [
    fact(
      w.consent,
      (one) => w.consents[`${one.consent}`],
      (one) => one.consent,
    ),
    fact(
      r.form,
      (one) => words.fieldwork.formVersion(form ?? words.fieldwork.unknownForm, one.number),
      (one) => one.number,
    ),
    fact(
      r.operator,
      (one) => people.get(one.operator_id) ?? words.fieldwork.unknownOperator,
      (one) => one.operator_id,
    ),
    fact(
      r.started,
      (one) => time(one.started_at),
      (one) => one.started_at,
    ),
    fact(
      r.completed,
      (one) => time(one.completed_at),
      (one) => one.completed_at,
    ),
    fact(
      w.faults,
      (one) => one.faults,
      (one) => JSON.stringify(one.fault_list),
    ),
  ];
  const count = [...facts, ...found].filter((one) => one.differs).length;
  const heads = [title(sides[0]), title(sides[1])] as const;
  return (
    <>
      <div className="mt-4 mb-4 grid gap-4 sm:grid-cols-2">
        {sides.map((one) => (
          <div key={one.id} className="border-l-[3px] border-line bg-panel p-4">
            <h2>{title(one)}</h2>
            <p>
              <StateTag of={one.state} />
            </p>
            <p className="text-small text-dust">
              {r.received}: {showTime(one.received_at)}
            </p>
            <Link href={recordPath(project, one.id)} className="inline-flex min-h-11 items-center">
              {w.open(copies.indexOf(one.id) + 1)}
            </Link>
          </div>
        ))}
      </div>
      <p role="status" className="font-semibold">
        {w.found(count)}
      </p>
      {!looking && hidden && <p className="max-w-prose">{w.hidden}</p>}
      {!looking && !hidden && !count && !names.found && (
        <p className="max-w-prose">{w.alsoHidden}</p>
      )}
      {count > 0 && (
        <label className="mt-2 flex min-h-12 w-fit cursor-pointer items-center gap-3">
          <input
            type="checkbox"
            checked={only}
            onChange={(e) => setOnly(e.target.checked)}
            className="size-5 shrink-0 accent-brass"
          />
          {w.onlyDifferent}
        </label>
      )}
      <section aria-labelledby="facts" className="mt-6">
        <h2 id="facts">{w.facts}</h2>
        <dl>
          {facts
            .filter((one) => one.differs || !only)
            .map((one) => (
              <Both key={one.name} heads={heads} {...one} />
            ))}
        </dl>
      </section>
      <section aria-labelledby="both" className="mt-8">
        <h2 id="both">
          <Titled of={r.answers} />
        </h2>
        <dl>
          {found
            .filter((one) => one.differs || !only)
            .map((one) => (
              <Both
                key={one.key}
                name={one.label}
                heads={heads}
                differs={one.differs}
                hidden={isLocked(one)}
                shown={[
                  one.left && <Answer key="left" line={one.left} looking={looking} />,
                  one.right && <Answer key="right" line={one.right} looking={looking} />,
                ]}
              />
            ))}
        </dl>
        {!found.length && <p className="mt-2">{r.noAnswers}</p>}
      </section>
      {looking ? (
        hidden && <p className="mt-6 text-dust">{r.namesThere}</p>
      ) : (
        <NamesBox
          names={names}
          body={w.namesBody}
          titles={{ [sides[0].id]: heads[0], [sides[1].id]: heads[1] }}
        />
      )}
    </>
  );
}

/** Nobody can say here whether these two are the same. */
const isLocked = ({ left, right }: Pair) =>
  hasHidden([left, right].filter((one) => one !== undefined));

/** One question with the answer of each copy, beside each other, or below on a phone. */
function Both({
  name,
  heads,
  shown,
  differs,
  hidden = false,
}: {
  name: string;
  heads: Two<string>;
  shown: Two<ReactNode>;
  differs: boolean;
  hidden?: boolean;
}) {
  return (
    <div
      className={`grid gap-x-6 gap-y-1 border-b border-l-[3px] border-b-raised py-3 pl-3 sm:grid-cols-2 ${differs ? 'border-l-brass' : 'border-l-transparent'}`}
    >
      <dt className="text-small text-dust sm:col-span-2">
        {name}
        {differs ? (
          <span className="font-semibold text-brass">
            {' '}
            <span aria-hidden="true">≠</span> {w.different}
          </span>
        ) : (
          !hidden && <span className="sr-only"> {w.same}</span>
        )}
      </dt>
      {shown.map((one, n) => (
        <dd key={heads[n]} className="min-w-0">
          <span className="text-small text-dust sm:sr-only">{heads[n]}: </span>
          {one ?? <span className="text-dust">{words.fieldwork.record.noAnswer}</span>}
        </dd>
      ))}
    </div>
  );
}

function Choose({
  project,
  id,
  copies,
  done,
}: {
  project: string;
  id: string;
  copies: string[];
  done: (kept: string) => void;
}) {
  const store = useQueryClient();
  const [keep, setKeep] = useState('');
  const [reason, setReason] = useState('');
  const calls = fieldApi(project);
  const form = useSend(
    (): Errors => ({
      ...(keep ? {} : { 'keep-1': w.noCopy }),
      ...(reason.trim() ? {} : { reason: words.fieldwork.record.noReason }),
    }),
    async () => {
      const again = () => store.invalidateQueries({ queryKey: recordsKey(project) });
      try {
        await calls.choose(id, { keep, seen: copies, reason: reason.trim() });
      } catch (error) {
        // Such as a copy that came in the meantime. It must be shown before it is set aside.
        if (error instanceof Refusal && error.status === 409) await again();
        throw error;
      }
      await again();
      setReason('');
      setKeep('');
      done(keep);
    },
  );
  return (
    <section
      aria-labelledby="choose"
      className="mt-10 max-w-3xl border-t-[3px] border-brass bg-panel p-4 sm:p-6"
    >
      <h2 id="choose" className="mb-4">
        <Titled of={w.choose} />
      </h2>
      <form noValidate onSubmit={form.submit}>
        <Problems form={form} />
        <fieldset className="mb-4 min-w-0">
          <legend className="sr-only">{w.choose[1]}</legend>
          {copies.map((one, n) => (
            <label key={one} className="flex min-h-12 cursor-pointer items-center gap-3 py-1">
              <input
                type="radio"
                id={`keep-${n + 1}`}
                name="keep"
                checked={keep === one}
                onChange={() => setKeep(one)}
                className="size-5 shrink-0 accent-brass"
              />
              {w.keep(n + 1)}
            </label>
          ))}
        </fieldset>
        <p className="mb-4">{w.all(copies.length)}</p>
        <Area
          id="reason"
          label={words.fieldwork.record.reason}
          hint={words.fieldwork.record.reasonHint}
          maxLength={1000}
          value={reason}
          onChange={(e) => setReason(e.target.value)}
          error={form.errors.reason}
        />
        <Button type="submit" label={w.save} busy={form.busy} />
      </form>
    </section>
  );
}
