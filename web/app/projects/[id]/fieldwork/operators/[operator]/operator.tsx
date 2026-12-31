'use client';

import { useQuery, useQueryClient } from '@tanstack/react-query';
import Link from 'next/link';
import { useState } from 'react';
import { Notice } from '@/components/area-head';
import { Button, Titled } from '@/components/button';
import { type Errors, Field, Problems, useSend } from '@/components/form';
import { Frame } from '@/components/frame';
import { useSaid } from '@/components/said';
import { Fault, isMissing, Loading, Missing } from '@/components/states';
import {
  fieldApi,
  type Operator,
  type Phone,
  recordsPath,
  spoken,
  teamKey,
  teamPath,
} from '@/lib/fieldwork';
import { isLook } from '@/lib/look';
import { showTime, words } from '@/lib/words';
import { Facts, Sure } from '../../parts';
import { OperatorState, useCounts } from '../../team';
import { FormsOf } from './forms-of';

const w = words.fieldwork.operator;

export function OperatorPage(props: { project: string; id: string }) {
  return <Frame>{() => <Desk {...props} />}</Frame>;
}

function Desk({ project, id }: { project: string; id: string }) {
  const looking = isLook(project);
  const calls = fieldApi(project);
  const store = useQueryClient();
  const { say, shown } = useSaid();
  const { data, error, refetch } = useQuery({
    queryKey: [...teamKey(project), id],
    queryFn: () => calls.operator(id),
  });
  const counts = useCounts(project);
  if (isMissing(error)) return <Missing back={teamPath(project)} label={w.back} />;
  if (!data) return error ? <Fault error={error} again={refetch} /> : <Loading />;
  const mine = counts.data?.filter((one) => one.operator_id === id);
  const received = mine?.reduce((sum, one) => sum + one.received, 0);
  const again = () => store.invalidateQueries({ queryKey: teamKey(project) });
  const down = data.state === 'stood_down';
  const over = !!data.late_until && new Date(data.late_until) < new Date();
  const shared = { project, operator: data, say, again };
  return (
    <>
      <Link href={teamPath(project)} className="inline-flex min-h-11 items-center">
        {w.back}
      </Link>
      <h1 className="font-label! normal-case!">{data.name}</h1>
      <p className="mb-4">
        {w.number(data.number)} · <OperatorState of={data.state} />
      </p>
      {shown}
      {data.state === 'paused' && <Notice tone="alert">{w.paused}</Notice>}
      {data.late_until && (
        <Notice>
          {over ? w.lateOver(showTime(data.late_until)) : w.late(showTime(data.late_until))}
        </Notice>
      )}
      <Facts
        of={[
          [w.added, showTime(data.created_at)],
          [w.joined, data.joined_at ? showTime(data.joined_at) : words.fieldwork.never],
          [w.last, data.last_sent_at ? showTime(data.last_sent_at) : words.fieldwork.never],
          [w.received, received ?? '…'],
        ]}
      />
      {!!received && (
        <p className="mt-2">
          <Link
            href={recordsPath(project, { operator: id })}
            className="inline-flex min-h-11 items-center"
          >
            {w.seeRecords}
          </Link>
        </p>
      )}
      {!looking && <Rename {...shared} />}
      <FormsOf {...shared} counts={mine} />
      {/* The server hides phones from the owner's look, and so nothing is asked or said here. */}
      {!looking && !down && <Code project={project} id={id} />}
      {!looking && <Phones {...shared} />}
      {!looking && <Standing {...shared} />}
    </>
  );
}

export type Shared = {
  project: string;
  operator: Operator;
  say: ReturnType<typeof useSaid>['say'];
  again: () => Promise<void>;
};

function Rename({ project, operator, say, again }: Shared) {
  const [name, setName] = useState<string>();
  const form = useSend(
    (): Errors => (name?.trim() ? {} : { name: words.fieldwork.team.noName }),
    async () => {
      await fieldApi(project).rename(operator.id, (name ?? '').trim());
      await again();
      setName(undefined);
      say(w.renamed);
    },
  );
  if (name === undefined)
    return (
      <Button
        kind="quiet"
        label={w.rename}
        className="mt-3"
        onClick={() => setName(operator.name)}
      />
    );
  return (
    <form noValidate onSubmit={form.submit} className="mt-4 max-w-xl bg-panel p-4">
      <Problems form={form} />
      <Field
        id="name"
        label={words.fieldwork.team.name}
        maxLength={200}
        autoComplete="off"
        autoFocus
        value={name}
        onChange={(e) => setName(e.target.value)}
        error={form.errors.name}
      />
      <div className="flex flex-wrap gap-2">
        <Button
          kind="quiet"
          label={words.fieldwork.cancel}
          data-sound="back"
          onClick={() => setName(undefined)}
        />
        <Button type="submit" label={w.renameGo} busy={form.busy} />
      </div>
    </form>
  );
}

/** A code to join with. It is held here only, and is gone when this page is left. */
function Code({ project, id }: { project: string; id: string }) {
  const [code, setCode] = useState<{ code: string; expires_at: string }>();
  const form = useSend(
    () => ({}),
    async () => setCode(await fieldApi(project).makeCode(id)),
  );
  return (
    <section aria-labelledby="code" className="mt-10 border-t border-raised pt-6">
      <h2 id="code">
        <Titled of={w.code} />
      </h2>
      <p className="my-3 max-w-prose">{w.codeHelp}</p>
      <Problems form={form} />
      <div role="status">
        {code && (
          <div className="mb-4 max-w-2xl border-l-[3px] border-brass bg-panel p-4 sm:p-6">
            <p className="mb-2 font-semibold">{w.codeShown}</p>
            {/* It stays on one line, so that nobody reads it as two codes. */}
            <p className="whitespace-nowrap font-mono text-[min(2.5rem,9vw)] leading-tight font-semibold tracking-wide">
              {code.code}
            </p>
            <p className="mt-3">{w.codeEnds(showTime(code.expires_at))}</p>
            <p className="text-dust">{w.codeTyping}</p>
            <p className="mt-3 text-small text-dust">{w.codeAloud}</p>
            <ol className="flex flex-wrap gap-x-4 gap-y-1">
              {spoken(code.code).map((word, n) => (
                // biome-ignore lint/suspicious/noArrayIndexKey: one letter can come twice.
                <li key={n}>{word}</li>
              ))}
            </ol>
          </div>
        )}
      </div>
      <div className="flex flex-wrap gap-2">
        {code && <Button kind="quiet" label={w.codeHide} onClick={() => setCode(undefined)} />}
        <Button
          kind="quiet"
          label={code ? w.codeAgain : w.codeMake}
          busy={form.busy}
          onClick={() => form.submit()}
        />
      </div>
    </section>
  );
}

function Phones({ project, operator, say }: Shared) {
  const store = useQueryClient();
  const [asked, setAsked] = useState<Phone>();
  const place = [...teamKey(project), operator.id, 'phones'];
  const { data, error, refetch } = useQuery({
    queryKey: place,
    queryFn: () => fieldApi(project).phones(operator.id),
  });
  return (
    <section aria-labelledby="phones" className="mt-10 border-t border-raised pt-6">
      <h2 id="phones">
        <Titled of={w.phones} />
      </h2>
      {!data && (error ? <Fault error={error} again={refetch} /> : <Loading />)}
      {data?.length === 0 && <p className="mt-3">{w.noPhones}</p>}
      <ul>
        {data?.map((phone) => {
          const about = [
            w.platforms[phone.platform],
            phone.app_version && w.app(phone.app_version),
          ].filter(Boolean);
          return (
            <li
              key={phone.id}
              className="flex flex-wrap items-center justify-between gap-x-6 gap-y-1 border-b border-raised py-3"
            >
              <div className="min-w-0 flex-1 basis-60">
                <p className="font-semibold">{about.join(', ')}</p>
                <p className="text-small text-dust">
                  {w.phoneJoined(showTime(phone.joined_at))} ·{' '}
                  {w.phoneSeen(showTime(phone.last_seen_at))}
                </p>
                {phone.cut_off_at && phone.late_until && (
                  <p>
                    <span aria-hidden="true">– </span>
                    {w.isCut(showTime(phone.cut_off_at))}{' '}
                    {new Date(phone.late_until) < new Date()
                      ? w.cutOver(showTime(phone.late_until))
                      : w.cutLate(showTime(phone.late_until))}
                  </p>
                )}
              </div>
              {!phone.cut_off_at && (
                <Button
                  kind="quiet"
                  label={w.cut}
                  aria-label={w.cutOf(w.platforms[phone.platform], showTime(phone.joined_at))}
                  onClick={() => setAsked(phone)}
                />
              )}
            </li>
          );
        })}
      </ul>
      {asked && (
        <Sure
          {...w.cutAsk}
          act={async () => {
            await fieldApi(project).cutOff(operator.id, asked.id);
            await store.invalidateQueries({ queryKey: place });
            setAsked(undefined);
            say(w.cutAsk.done);
          }}
          close={() => setAsked(undefined)}
        />
      )}
    </section>
  );
}

function Standing({ project, operator, say, again }: Shared) {
  const [asked, setAsked] = useState(false);
  const calls = fieldApi(project);
  const back = useSend(
    () => ({}),
    async () => {
      await calls.bringBack(operator.id);
      await again();
      say(w.isBack);
    },
  );
  const down = operator.state === 'stood_down';
  return (
    <section aria-labelledby="standing" className="mt-10 border-t border-raised pt-6">
      <h2 id="standing">
        <Titled of={down ? w.back_ : w.down} />
      </h2>
      {!down && <p className="mt-3 max-w-prose">{w.downHelp}</p>}
      <Problems form={back} />
      <div className="mt-3">
        {down ? (
          <Button label={w.back_} busy={back.busy} onClick={() => back.submit()} />
        ) : (
          <Button kind="quiet" label={w.down} onClick={() => setAsked(true)} />
        )}
      </div>
      {asked && (
        <Sure
          {...w.downAsk}
          title={w.downAsk.title(operator.name)}
          act={async () => {
            const now = await calls.standDown(operator.id);
            await again();
            setAsked(false);
            say(w.downAsk.done(showTime(now.late_until ?? '')));
          }}
          close={() => setAsked(false)}
        />
      )}
    </section>
  );
}
