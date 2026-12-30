'use client';

import { useMutation, useQueryClient } from '@tanstack/react-query';
import { useState } from 'react';
import { Notice } from '@/components/area-head';
import { Button, Titled } from '@/components/button';
import { Area, type Errors, Field, Problems, useSend } from '@/components/form';
import type { Say } from '@/components/said';
import { Refusal } from '@/lib/api';
import { sameKey } from '@/lib/repeat';
import {
  alreadyHere,
  detailsOf,
  libraryKey,
  lineOf,
  type NoReply,
  type Source,
  sourcesApi,
  type Work,
  webLink,
} from '@/lib/sources';
import { words } from '@/lib/words';
import { SourceForm } from './source-form';

const w = words.sources;
type Way = keyof typeof w.adding.ways;
type Shared = { project: string; sources: Source[]; say: Say; open: (id: string) => void };

/** The three ways to add a source. Each one looks it up before it is called real. */
export function AddSource({ close, ...shared }: Shared & { close: () => void }) {
  const [way, setWay] = useState<Way>('search');
  return (
    <section
      aria-labelledby="adding"
      className="mb-8 border-t-[3px] border-brass bg-panel p-4 sm:p-6"
    >
      <div className="flex flex-wrap items-start justify-between gap-3">
        <h2 id="adding">
          <Titled of={w.adding.title} />
        </h2>
        <Button kind="quiet" label={w.adding.close} data-sound="back" onClick={close} />
      </div>
      <fieldset className="my-4">
        <legend className="mb-2">{w.adding.how}</legend>
        <div className="flex flex-wrap gap-2">
          {(Object.keys(w.adding.ways) as Way[]).map((one) => (
            <label
              key={one}
              className="flex min-h-12 cursor-pointer items-center gap-2 border border-line px-3 hover:bg-raised has-checked:border-brass has-checked:bg-raised has-focus-visible:outline-3 has-focus-visible:outline-offset-2 has-focus-visible:outline-brass"
            >
              <input
                type="radio"
                name="way"
                className="size-4 shrink-0 accent-brass"
                checked={way === one}
                onChange={() => setWay(one)}
              />
              {w.adding.ways[one]}
            </label>
          ))}
        </div>
      </fieldset>
      {/* What was searched for stays while somebody looks at another way. */}
      <div hidden={way !== 'search'}>
        <Search {...shared} />
      </div>
      {way === 'hand' && (
        <SourceForm
          project={shared.project}
          done={(id, said, bad) => {
            shared.say(said, { bad });
            shared.open(id);
          }}
          close={close}
        />
      )}
      {way === 'list' && <PasteList project={shared.project} say={shared.say} close={close} />}
    </section>
  );
}

/** One line for each supplier that was silent, so that nobody takes it for a no. */
export function Silent({ missing, hint }: { missing: NoReply[]; hint?: string }) {
  if (!missing.length) return null;
  return (
    <Notice>
      <ul>
        {missing.map(({ supplier, reason }) => (
          <li key={supplier}>
            <span aria-hidden="true" className="text-brass">
              ▲{' '}
            </span>
            {w.silent(w.suppliers[supplier], w.reasons[reason])}
          </li>
        ))}
      </ul>
      {hint && <p>{hint}</p>}
    </Notice>
  );
}

function Search({ project, sources, say, open }: Shared) {
  const [about, setAbout] = useState('');
  const [found, setFound] = useState<{ about: string; works: Work[]; missing: NoReply[] }>();
  const form = useSend(
    (): Errors => (about.trim().length < 3 ? { about: w.search.short } : {}),
    async () => {
      setFound(undefined);
      const wanted = about.trim();
      setFound({ about: wanted, ...(await sourcesApi(project).search(wanted)) });
    },
  );
  return (
    <>
      <form noValidate onSubmit={form.submit} className="max-w-2xl">
        <Problems form={form} />
        <Field
          id="about"
          label={w.search.label}
          hint={w.search.hint}
          maxLength={500}
          value={about}
          onChange={(e) => setAbout(e.target.value)}
          error={form.errors.about}
        />
        <Button type="submit" label={w.search.button} busy={form.busy} />
      </form>
      <div role="status" className="mt-4">
        {form.busy && <p>{w.search.working}</p>}
        {found && (
          <p className="mb-3 font-semibold">
            {found.works.length
              ? w.search.found(found.works.length, found.about)
              : (found.missing.length ? w.search.noneSure : w.search.none)(found.about)}
          </p>
        )}
        {found && <Silent missing={found.missing} hint={w.search.missing} />}
      </div>
      {!!found?.works.length && (
        <ul className="border-t border-raised">
          {found.works.map((work) => (
            <Result
              key={Object.values(work.records ?? {}).join(' ') || work.title}
              project={project}
              work={work}
              here={alreadyHere(sources, work)}
              say={say}
              open={open}
            />
          ))}
        </ul>
      )}
    </>
  );
}

function Result({
  project,
  work,
  here,
  say,
  open,
}: {
  project: string;
  work: Work;
  here?: Source;
  say: Say;
  open: (id: string) => void;
}) {
  const store = useQueryClient();
  const [key] = useState(sameKey);
  const add = useMutation({
    networkMode: 'always',
    mutationFn: () => {
      const details = detailsOf(work);
      return sourcesApi(project).add(details, key(details));
    },
    onSuccess: async (made) => {
      await store.invalidateQueries({ queryKey: libraryKey(project) });
      say(w.adding.added(made.details.title), {
        more: <Button kind="quiet" label={w.adding.open} onClick={() => open(made.id)} />,
      });
    },
  });
  const copy = webLink(work.open_copy);
  return (
    <li className="border-b border-raised py-3">
      <article aria-label={work.title}>
        <h3 className="font-semibold">{work.title}</h3>
        <p className="text-small text-dust">
          {lineOf(work)}
          {work.doi && ` · ${work.doi}`}
        </p>
        {work.retracted && (
          <p className="my-2 border-l-[3px] border-alert bg-raised p-3">
            <span className="font-semibold text-alert">
              <span aria-hidden="true">◆ </span>
              {w.retractedTitle}
            </span>{' '}
            {w.retractedBody}
          </p>
        )}
        {work.abstract && (
          <details>
            <summary className="min-h-12 cursor-pointer py-3">{w.search.abstract}</summary>
            <p className="mb-3 max-w-prose">{work.abstract}</p>
          </details>
        )}
        <div className="mt-2 flex flex-wrap items-center gap-x-4 gap-y-2">
          {here ? (
            <>
              <span>
                <span aria-hidden="true" className="text-clear">
                  ✓{' '}
                </span>
                {w.search.here}
              </span>
              <Button
                kind="quiet"
                label={w.adding.open}
                aria-label={`${w.adding.open}: ${work.title}`}
                onClick={() => open(here.id)}
              />
            </>
          ) : (
            <Button
              kind="quiet"
              label={w.search.add}
              aria-label={`${w.search.add}: ${work.title}`}
              busy={add.isPending}
              onClick={() => add.mutate()}
            />
          )}
          {copy && (
            <a
              href={copy}
              target="_blank"
              rel="noreferrer"
              className="inline-flex min-h-12 items-center"
            >
              {w.search.openCopy}
            </a>
          )}
        </div>
        {add.error instanceof Refusal && (
          <p role="alert" className="mt-2 text-alert">
            {add.error.inFull}
          </p>
        )}
      </article>
    </li>
  );
}

function PasteList({ project, say, close }: { project: string; say: Say; close: () => void }) {
  const [text, setText] = useState('');
  const [unreadable, setUnreadable] = useState<string[]>();
  const [key] = useState(sameKey);
  const store = useQueryClient();
  const form = useSend(
    (): Errors => (text.trim() ? {} : { 'source-list': w.paste.none }),
    async () => {
      const wanted = text.trim();
      const got = await sourcesApi(project).addList(wanted, key(wanted));
      await store.invalidateQueries({ queryKey: libraryKey(project) });
      const repeated = !got.added && !got.already && !got.unreadable.length;
      say(repeated ? w.paste.twice : w.paste.done(got.added, got.already));
      if (!got.unreadable.length) return close();
      setUnreadable(got.unreadable);
      setText('');
    },
  );
  return (
    <form noValidate onSubmit={form.submit} className="max-w-3xl">
      <Problems form={form} />
      {unreadable && (
        <Notice>
          <p>{w.paste.unreadable(unreadable.length)}</p>
          <ul className="list-disc pl-6">
            {unreadable.map((line) => (
              <li key={line}>{line}</li>
            ))}
          </ul>
        </Notice>
      )}
      <Area
        id="source-list"
        label={w.paste.label}
        hint={w.paste.hint}
        rows={6}
        maxLength={100_000}
        value={text}
        onChange={(e) => setText(e.target.value)}
        error={form.errors['source-list']}
      />
      <Button type="submit" label={w.paste.button} busy={form.busy} />
    </form>
  );
}
