'use client';

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import Link from 'next/link';
import { useState } from 'react';
import { Notice } from '@/components/area-head';
import { Button, linkLook, Titled, TwoLines } from '@/components/button';
import { Area, type Errors, Problems, useSend } from '@/components/form';
import { Frame } from '@/components/frame';
import { useSaid } from '@/components/said';
import { Fault, isMissing, Loading, Missing } from '@/components/states';
import { Refusal } from '@/lib/api';
import {
  type Decision,
  type FieldRecord,
  faultText,
  fieldApi,
  firstLanguage,
  hasHidden,
  type Identity,
  KEEPS_ALL,
  linesOf,
  type Media,
  namesOf,
  questionsOf,
  recordKey,
  recordName,
  recordPath,
  recordsKey,
  recordsPath,
  teamPath,
} from '@/lib/fieldwork';
import { inWords } from '@/lib/form-words';
import { type Definition, formPath } from '@/lib/forms';
import { isLook } from '@/lib/look';
import { showTime, words } from '@/lib/words';
import { Facts, StateTag, useForms, useTeam, useVersion } from '../../parts';
import { Answers } from '../answers';
import { NamesBox, useNames } from '../names';

const w = words.fieldwork.record;
const DECISIONS = Object.keys(w.decisions) as Decision[];

export function RecordPage(props: { project: string; id: string }) {
  return <Frame>{() => <Open {...props} />}</Frame>;
}

function Open({ project, id }: { project: string; id: string }) {
  const { data, error, refetch } = useQuery({
    queryKey: recordKey(project, id),
    queryFn: () => fieldApi(project).record(id),
  });
  const version = useVersion(project, data?.instrument_id, data?.number);
  if (isMissing(error)) return <Missing back={recordsPath(project)} label={w.back} />;
  if (!data) return error ? <Fault error={error} again={refetch} /> : <Loading />;
  if (!version.data) {
    return version.error ? <Fault error={version.error} again={version.refetch} /> : <Loading />;
  }
  return <Desk project={project} record={data} definition={version.data.definition} />;
}

function Desk({
  project,
  record,
  definition,
}: {
  project: string;
  record: FieldRecord;
  definition: Definition;
}) {
  const looking = isLook(project);
  const { say, shown } = useSaid();
  const names = useNames(project, [record.id]);
  const opened = names.found?.[record.id];
  const team = useTeam(project);
  const forms = useForms(project);
  const operator = team.data?.find((one) => one.id === record.operator_id);
  const title = forms.data?.find((one) => one.id === record.instrument_id)?.title;
  const { state, late, copies, fault_list: faults, same_number_ids: same } = record;
  // Without a yes, nothing at all was kept.
  const agreed = record.consent === true || !definition.requires_consent;
  const kept = agreed && record.consent !== false;
  const lines = kept
    ? linesOf(definition, record.answers, opened && namesOf(opened), record.closed)
    : [];
  // Only of a record without any mark it is certain that nothing more was sent.
  const mayHoldMore =
    kept && (hasHidden(lines) || !!opened || faults.length > 0 || state !== 'new');
  const time = (iso: string | null) => (iso ? showTime(iso) : w.noTime);
  return (
    <>
      <Link href={recordsPath(project)} className="inline-flex min-h-11 items-center">
        {w.back}
      </Link>
      <h1 className="font-label! normal-case!">{recordName(record)}</h1>
      <p className="mb-4 font-semibold">
        <StateTag of={state} />
      </p>
      {shown}
      {copies.length > 0 && (
        <Notice tone={state === 'conflict' ? 'alert' : 'line'}>
          <p className="mb-3">{w.copies(copies.length)}</p>
          <Link href={recordPath(project, record.id, '/copies')} className={linkLook('quiet')}>
            <TwoLines of={w.compare} />
          </Link>
        </Notice>
      )}
      {late && <Notice>{w.late}</Notice>}
      {same.length > 0 && (
        <Notice>
          <p>{w.same}</p>
          <ul>
            {same.map((id, n) => (
              <li key={id}>
                <Link href={recordPath(project, id)} className="inline-flex min-h-11 items-center">
                  {w.sameLink(n + 1, same.length)}
                </Link>
              </li>
            ))}
          </ul>
        </Notice>
      )}
      <Facts
        of={[
          [
            w.form,
            <Link
              key="form"
              href={formPath(project, record.instrument_id, `/versions/${record.number}`)}
            >
              {words.fieldwork.formVersion(title ?? words.fieldwork.unknownForm, record.number)}
            </Link>,
          ],
          [
            w.operator,
            <Link key="operator" href={teamPath(project, record.operator_id)}>
              {operator
                ? words.fieldwork.operatorNamed(operator.name, operator.number)
                : words.fieldwork.unknownOperator}
            </Link>,
          ],
          [w.started, time(record.started_at)],
          [w.completed, time(record.completed_at)],
          [w.received, showTime(record.received_at)],
          [w.app, record.app_version ?? w.noTime],
          [w.id, record.id],
        ]}
      />
      <p className="mt-2 text-small text-dust">{w.phoneClock}</p>

      <section aria-labelledby="faults" className="mt-10">
        <h2 id="faults">
          <Titled of={w.faults} />
        </h2>
        {!faults.length && <p className="mt-3">{w.noFaults}</p>}
        <ul className="max-w-3xl">
          {faults.map((one, n) => {
            const { about, says } = faultText(one, definition);
            return (
              // biome-ignore lint/suspicious/noArrayIndexKey: the list of one record never changes.
              <li key={n} className="border-b border-raised py-2">
                <p className="font-semibold">
                  <span aria-hidden="true" className="text-brass">
                    ▲{' '}
                  </span>
                  {about}
                </p>
                <p>{says}</p>
              </li>
            );
          })}
        </ul>
        {!looking && kept && faults.some((one) => KEEPS_ALL.has(one.what)) && (
          <p className="mt-3 max-w-prose text-dust">{w.kept}</p>
        )}
      </section>

      <section aria-labelledby="answers" className="mt-10 max-w-3xl">
        <h2 id="answers" className="mb-2">
          <Titled of={w.answers} />
        </h2>
        {record.consent === false ? (
          <p>{w.refused}</p>
        ) : kept && !faults.some((one) => one.what === 'too_big') ? (
          <Answers lines={lines} looking={looking} />
        ) : (
          <p>{w.noAnswers}</p>
        )}
      </section>

      {record.media.length > 0 && (
        <Files project={project} record={record} definition={definition} opened={opened} />
      )}
      {looking
        ? hasHidden(lines) && <p className="mt-6 text-dust">{w.namesThere}</p>
        : mayHoldMore && <NamesBox names={names} />}
      {!looking && <Decide project={project} record={record} say={say} />}
      {record.reviews.length > 0 && (
        <section aria-labelledby="reviews" className="mt-10 max-w-3xl">
          <h2 id="reviews">
            <Titled of={w.reviews} />
          </h2>
          <ul>
            {record.reviews.map((one) => (
              <li key={one.created_at} className="border-b border-raised py-2">
                <p>
                  <StateTag of={one.decision} />
                  <span className="text-small text-dust"> · {showTime(one.created_at)}</span>
                </p>
                <p className="whitespace-pre-line">{one.reason}</p>
              </li>
            ))}
          </ul>
        </section>
      )}
    </>
  );
}

function Files({
  project,
  record,
  definition,
  opened,
}: {
  project: string;
  record: FieldRecord;
  definition: Definition;
  opened?: Identity;
}) {
  const [old, setOld] = useState(false);
  const asked = new Map(questionsOf(definition).map((one) => [one.key, one]));
  const get = useMutation({
    mutationFn: async (one: Media) => {
      if (!one.identifying) return fieldApi(project).downloadMedia(record.id, one.id);
      const link = opened?.media.find((l) => l.media_id === one.id);
      const good = !!link && new Date(link.expires_at) > new Date();
      setOld(!good);
      if (good) window.location.assign(link.url);
    },
  });
  return (
    <section aria-labelledby="files" className="mt-10 max-w-3xl">
      <h2 id="files">{w.files}</h2>
      {get.error instanceof Refusal && (
        <p role="alert" className="mt-3 text-alert">
          {get.error.inFull}
        </p>
      )}
      {old && (
        <p role="alert" className="mt-3 text-alert">
          {w.namesOld}
        </p>
      )}
      <ul>
        {record.media.map((one) => {
          const question = asked.get(one.question_key);
          const label = inWords(question?.label, firstLanguage(definition)) || one.question_key;
          const same = record.media.filter(
            (m) => m.question_key === one.question_key && m.row === one.row,
          );
          const about = one.row === null ? label : `${label} (${w.row(one.row + 1)})`;
          const name = w.fileOf(about, same.indexOf(one) + 1, same.length);
          const locked = one.identifying && !opened;
          return (
            <li
              key={one.id}
              className="flex flex-wrap items-center justify-between gap-x-6 gap-y-2 border-b border-raised py-3"
            >
              <div className="min-w-0 flex-1 basis-60">
                <p className="font-semibold">{name}</p>
                <p className="text-small text-dust">
                  {one.state === 'refused' && (
                    <span aria-hidden="true" className="text-alert">
                      ▲{' '}
                    </span>
                  )}
                  {w.fileStates[one.state]} {one.reason}
                  {one.state === 'arrived' && locked && ` ${w.fileLocked}`}
                </p>
              </div>
              {one.state === 'arrived' && !locked && (
                <Button
                  kind="quiet"
                  label={w.download}
                  aria-label={w.downloadOf(name)}
                  busy={get.isPending && get.variables?.id === one.id}
                  onClick={() => get.mutate(one)}
                />
              )}
            </li>
          );
        })}
      </ul>
    </section>
  );
}

function Decide({
  project,
  record,
  say,
}: {
  project: string;
  record: FieldRecord;
  say: (text: string) => void;
}) {
  const store = useQueryClient();
  const [decision, setDecision] = useState<Decision>();
  const [reason, setReason] = useState('');
  const again = () => store.invalidateQueries({ queryKey: recordsKey(project) });
  const form = useSend(
    (): Errors => ({
      ...(decision ? {} : { 'decide-accepted': w.noDecision }),
      ...(reason.trim() ? {} : { reason: w.noReason }),
    }),
    async () => {
      if (!decision) return;
      try {
        const now = await fieldApi(project).review(record.id, { decision, reason: reason.trim() });
        store.setQueryData(recordKey(project, record.id), now);
      } catch (error) {
        // Such as a second copy that came in the meantime. What was typed stays.
        if (error instanceof Refusal && error.status === 409) await again();
        throw error;
      }
      await again();
      setDecision(undefined);
      setReason('');
      say(`${w.secured} ${w.decided[decision]}`);
    },
  );
  const { state, copies } = record;
  // Only the copy that counts can be decided about. The server refuses the others.
  const wait =
    copies.length > 0 &&
    (state === 'conflict' ? w.decideFirst : state === 'set_aside' && w.decideAside);
  return (
    <section
      aria-labelledby="decide"
      className="mt-10 max-w-3xl border-t-[3px] border-brass bg-panel p-4 sm:p-6"
    >
      <h2 id="decide" className="mb-4">
        <Titled of={w.decide} />
      </h2>
      <Problems form={form} />
      {wait ? (
        <>
          <p className="mb-4">{wait}</p>
          {reason.trim() && (
            <p className="mb-4 whitespace-pre-line">
              <span className="font-semibold">{w.typed}</span> {reason}
            </p>
          )}
          <Link
            href={recordPath(project, record.id, '/copies')}
            className={linkLook(state === 'conflict' ? 'main' : 'quiet')}
          >
            <TwoLines of={w.compare} />
          </Link>
        </>
      ) : (
        <form noValidate onSubmit={form.submit}>
          <fieldset className="mb-4 min-w-0">
            <legend className="mb-1 font-semibold">{w.decision}</legend>
            {DECISIONS.map((one) => (
              <label key={one} className="flex min-h-12 cursor-pointer items-center gap-3 py-1">
                <input
                  type="radio"
                  id={`decide-${one}`}
                  name="decision"
                  checked={decision === one}
                  onChange={() => setDecision(one)}
                  className="size-5 shrink-0 accent-brass"
                />
                <span>
                  {w.decisions[one][0]}
                  <span className="block text-small text-dust">{w.decisions[one][1]}</span>
                </span>
              </label>
            ))}
          </fieldset>
          <Area
            id="reason"
            label={w.reason}
            hint={w.reasonHint}
            maxLength={1000}
            value={reason}
            onChange={(e) => setReason(e.target.value)}
            error={form.errors.reason}
          />
          <Button type="submit" label={w.save} busy={form.busy} />
        </form>
      )}
    </section>
  );
}
