'use client';

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import Link from 'next/link';
import { useEffect, useRef, useState } from 'react';
import { Notice } from '@/components/area-head';
import { Button, linkLook, Titled, TwoLines } from '@/components/button';
import { Frame } from '@/components/frame';
import { Fault, isMissing, Loading, Missing } from '@/components/states';
import { Refusal } from '@/lib/api';
import { areaPath } from '@/lib/areas';
import { leftBehind } from '@/lib/device-store';
import {
  type Covered,
  type Finding,
  type FormCheck,
  formKey,
  formPath,
  formsApi,
  formsKey,
  type Instrument,
} from '@/lib/forms';
import { isLook } from '@/lib/look';
import { words } from '@/lib/words';

const w = words.forms;
const c = w.check;
const toField = words.areas.names.deployment;

export function CheckPage({ project, form }: { project: string; form: string }) {
  return <Frame>{() => <Desk project={project} form={form} />}</Frame>;
}

function Desk({ project, form }: { project: string; form: string }) {
  const calls = formsApi(project);
  const [done, setDone] = useState<number>();
  const { data, error, refetch, isFetchedAfterMount } = useQuery({
    queryKey: [...formKey(project, form), 'final'],
    // The check first. If somebody saves in between, publishing with its version is refused.
    queryFn: async () => {
      const shown = await calls.show(form);
      if (!shown.draft || shown.archived_at) return { shown };
      const check = await calls.check(form);
      const left = await leftBehind(form).catch(() => []);
      return { shown, check, unsent: left.length > 0 };
    },
  });
  if (isMissing(error) || isLook(project))
    return <Missing back={areaPath(project, 'loadout')} label={w.toList} />;
  if (done) return <Done project={project} form={form} number={done} />;
  if (!data || !isFetchedAfterMount)
    return error ? <Fault error={error} again={refetch} /> : <Loading />;
  const { shown, check, unsent } = data;
  return (
    <>
      <Link href={formPath(project, form)} className="inline-flex min-h-11 items-center">
        {c.back}
      </Link>
      <h1>{c.title}</h1>
      <p className="mb-6 text-dust">{c.line}</p>
      {!check ? (
        <p>{shown.archived_at ? w.awayNote : c.noDraft}</p>
      ) : (
        <Final
          project={project}
          shown={shown}
          check={check}
          unsent={!!unsent}
          again={refetch}
          done={setDone}
        />
      )}
    </>
  );
}

function Final({
  project,
  shown,
  check,
  unsent,
  again,
  done,
}: {
  project: string;
  shown: Instrument;
  check: FormCheck;
  unsent: boolean;
  again: () => unknown;
  done: (number: number) => void;
}) {
  const store = useQueryClient();
  const { number, row_version, problems, advice, coverage, can_publish } = check;
  const publish = useMutation({
    mutationFn: () => formsApi(project).publish(shown.id, number, row_version),
    onSuccess: async () => {
      await store.invalidateQueries({ queryKey: formsKey(project), refetchType: 'none' });
      done(number);
    },
    onError: (problem) => {
      if (!(problem instanceof Refusal)) throw problem;
      if (problem.status) again();
    },
  });
  const { languages = [], requires_consent, consent_text } = shown.draft?.definition ?? {};
  const ready = can_publish && !unsent;
  return (
    <>
      <p className="mb-6 font-semibold">{c.facts(number, shown.title)}</p>
      {publish.error instanceof Refusal && (
        <Notice tone="alert" role="alert">
          {publish.error.inFull}
        </Notice>
      )}
      {unsent && <Notice tone="alert">{c.unsent}</Notice>}
      {problems.length > 0 ? (
        <Findings project={project} form={shown.id} of={c.problems} items={problems} />
      ) : (
        <Notice tone="clear">
          <span aria-hidden="true" className="text-clear">
            ✓{' '}
          </span>
          {c.ready}
        </Notice>
      )}
      {advice.length > 0 && (
        <Findings project={project} form={shown.id} of={c.advice} items={advice} />
      )}
      <Coverage items={coverage} />
      <section aria-labelledby="consent" className="mt-10">
        <h2 id="consent">{c.consent}</h2>
        {requires_consent ? (
          <>
            <p className="mb-3 text-small text-dust">{c.consentLine}</p>
            {languages.map((language) => (
              <div key={language} className="respondent mb-3 max-w-prose p-4">
                {languages.length > 1 && (
                  <h3 className="font-semibold">{w.languageNames[language] ?? language}</h3>
                )}
                <p lang={language} className="whitespace-pre-line">
                  {consent_text?.[language]}
                </p>
              </div>
            ))}
          </>
        ) : (
          <p>{c.noConsent}</p>
        )}
      </section>
      <section
        aria-labelledby="publish"
        className="mt-10 max-w-2xl border-t-[3px] border-brass bg-panel p-4 sm:p-6"
      >
        <h2 id="publish">{c.publish(number)}</h2>
        <p className="my-3">{c.forever}</p>
        {!ready && <p className="mb-3 text-dust">{c.problems[1]}.</p>}
        <div className="flex flex-wrap gap-2">
          <Link href={formPath(project, shown.id)} data-sound="back" className={linkLook('quiet')}>
            <TwoLines of={c.keep} />
          </Link>
          {ready && (
            <Button label={c.go} busy={publish.isPending} onClick={() => publish.mutate()} />
          )}
        </div>
      </section>
    </>
  );
}

const FIRST = 8;

/** What the check found. Each one leads to the question or section that it is about. */
function Findings({
  project,
  form,
  of,
  items,
}: {
  project: string;
  form: string;
  of: readonly [string, string];
  items: Finding[];
}) {
  const [all, setAll] = useState(false);
  const id = of[0].toLowerCase().replaceAll(' ', '-');
  const stops = items.some((one) => one.stops);
  const shown = all || stops ? items : items.slice(0, FIRST);
  const to = ({ key, section, component_id }: Finding) => {
    if (component_id) return undefined; // A part of the study, which any question may serve.
    const query = key
      ? `?question=${encodeURIComponent(key)}`
      : section
        ? `?section=${section}`
        : '';
    return formPath(project, form, query);
  };
  return (
    <section aria-labelledby={id} className="mt-8">
      <h2 id={id}>
        <Titled of={of} />
      </h2>
      <ul>
        {shown.map((one) => {
          const link = to(one);
          return (
            <li
              key={`${one.code}${one.text}`}
              className="flex flex-wrap items-center justify-between gap-x-4 border-b border-raised py-2"
            >
              <p className="min-w-0 flex-1 basis-64">
                <span aria-hidden="true" className={one.stops ? 'text-alert' : 'text-brass'}>
                  {one.stops ? '▲ ' : '■ '}
                </span>
                {one.text}
              </p>
              {link && (
                <Link
                  href={link}
                  aria-label={`${c.open}: ${one.text}`}
                  className="inline-flex min-h-11 items-center"
                >
                  {c.open}
                </Link>
              )}
            </li>
          );
        })}
      </ul>
      {shown.length < items.length && (
        <Button
          kind="quiet"
          className="mt-3"
          label={c.adviceMore(items.length)}
          onClick={() => setAll(true)}
        />
      )}
    </section>
  );
}

function Coverage({ items }: { items: Covered[] }) {
  const missing = items.filter(
    (one) => !one.served && (one.kind === 'objective' || one.kind === 'variable'),
  );
  const line = (one: Covered) => (
    <li key={one.component_id} className="border-b border-raised py-2">
      <span aria-hidden="true" className={one.served ? 'text-clear' : 'text-brass'}>
        {one.served ? '✓ ' : '■ '}
      </span>
      {one.name}
      <span className="block text-small text-dust">
        {words.research.kinds[one.kind]} · {one.served ? c.by(one.questions.length) : c.not}
      </span>
    </li>
  );
  return (
    <section aria-labelledby="coverage" className="mt-10">
      <h2 id="coverage">
        <Titled of={c.coverage} />
      </h2>
      {!items.length ? (
        <p>{c.noStudy}</p>
      ) : (
        <>
          <p className="mt-2">{missing.length ? c.gaps : c.covered}</p>
          {missing.length > 0 && <ul className="max-w-prose">{missing.map(line)}</ul>}
          <details>
            <summary className="flex min-h-12 w-fit cursor-pointer items-center text-intel underline">
              {c.served}
            </summary>
            <ul className="max-w-prose">{items.map(line)}</ul>
          </details>
        </>
      )}
    </section>
  );
}

function Done({ project, form, number }: { project: string; form: string; number: number }) {
  const title = useRef<HTMLHeadingElement>(null);
  useEffect(() => title.current?.focus(), []);
  return (
    <>
      <h1 ref={title} tabIndex={-1} className="outline-none">
        {c.done(number)}
      </h1>
      <p className="my-4">{c.doneBody}</p>
      <div className="flex flex-wrap gap-2">
        <Link href={formPath(project, form, `/versions/${number}`)} className={linkLook()}>
          <span className="font-label text-label font-semibold">{c.see(number)}</span>
        </Link>
        <Link href={areaPath(project, 'deployment')} className={linkLook('quiet')}>
          <TwoLines of={[toField[0], toField[1]]} />
        </Link>
        <Link href={areaPath(project, 'loadout')} className={linkLook('quiet')}>
          <span className="font-label text-label font-semibold">{w.toList}</span>
        </Link>
      </div>
    </>
  );
}
