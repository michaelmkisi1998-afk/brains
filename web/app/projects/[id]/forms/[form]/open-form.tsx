'use client';

import { useMutation, useQuery } from '@tanstack/react-query';
import Link from 'next/link';
import { useState } from 'react';
import { Notice } from '@/components/area-head';
import { Button, Titled } from '@/components/button';
import { Frame } from '@/components/frame';
import { useSaid } from '@/components/said';
import { Fault, isMissing, Loading, Missing } from '@/components/states';
import { Refusal } from '@/lib/api';
import { areaPath } from '@/lib/areas';
import { formKey, formPath, formsApi, type Instrument } from '@/lib/forms';
import { isLook } from '@/lib/look';
import { sameKey } from '@/lib/repeat';
import { studyApi, studyKey } from '@/lib/research';
import { showTime, words } from '@/lib/words';
import { Builder } from './builder';
import { Reading } from './reading';
import { useForm } from './use-form';

const w = words.forms;

export function FormPage({ project, form }: { project: string; form: string }) {
  return <Frame wide>{(me) => <Desk user={me.id} project={project} form={form} />}</Frame>;
}

function Desk({ user, project, form }: { user: string; project: string; form: string }) {
  const looking = isLook(project);
  const { open, error, again } = useForm({ user, project, form, reads: looking });
  const { say, shown: said } = useSaid();
  const study = useQuery({ queryKey: studyKey(project), queryFn: studyApi(project).show });
  const [key] = useState(sameKey);
  const change = useMutation({
    mutationFn: async (what: 'bringBack' | 'start') => {
      const calls = formsApi(project);
      if (what === 'bringBack') return calls.bringBack(form);
      return calls.startAgain(form, key(open?.shown.published[0]?.number));
    },
    onSuccess: (now, what) => {
      again();
      say(what === 'start' && now.draft ? w.started(now.draft.number) : w.isBack(now.title));
    },
    onError: (problem) => {
      if (!(problem instanceof Refusal)) throw problem;
      say(problem.inFull, { bad: true });
    },
  });
  if (isMissing(error)) return <Missing back={areaPath(project, 'loadout')} label={w.toList} />;
  const fault = error ?? study.error;
  if (!open || !study.data) {
    const retry = () => {
      again();
      study.refetch();
    };
    return fault ? <Fault error={fault} again={retry} /> : <Loading />;
  }
  const { shown, saver } = open;
  const parts = study.data.components;
  const newest = shown.published[0];
  return (
    <>
      <Link href={areaPath(project, 'loadout')} className="inline-flex min-h-11 items-center">
        {w.toList}
      </Link>
      {saver ? (
        <Builder
          key={open.page}
          project={project}
          open={{ ...open, saver }}
          parts={parts}
          say={say}
          said={said}
        />
      ) : (
        <>
          <h1>{shown.title}</h1>
          <p className="mb-4 text-dust">{w.kinds[shown.kind][0]}</p>
          {said}
          {shown.archived_at ? (
            <Notice>
              <p>{looking ? w.state.away : w.awayNote}</p>
              {!looking && (
                <Button
                  className="mt-3"
                  label={w.bringBack}
                  busy={change.isPending}
                  onClick={() => change.mutate('bringBack')}
                />
              )}
            </Notice>
          ) : (
            !looking && (
              <div className="mb-6">
                {open.waiting && <Notice>{w.waiting}</Notice>}
                <p className="mb-3 max-w-prose">{w.newVersionHelp}</p>
                <Button
                  label={w.newVersion}
                  busy={change.isPending}
                  onClick={() => change.mutate('start')}
                />
              </div>
            )
          )}
          {shown.draft ? (
            <>
              <h2 className="mt-6 mb-2">{w.reading.draft(shown.draft.number)}</h2>
              <Reading
                definition={shown.draft.definition}
                serves={shown.draft.serves}
                parts={parts}
              />
            </>
          ) : (
            newest && <Newest project={project} shown={shown} parts={parts} />
          )}
        </>
      )}
      <Versions project={project} shown={shown} />
    </>
  );
}

/** The version that is in use, for a form without a draft. */
function Newest({
  project,
  shown: { id, published },
  parts,
}: {
  project: string;
  shown: Instrument;
  parts: Parameters<typeof Reading>[0]['parts'];
}) {
  const number = published[0]?.number ?? 0;
  const { data, error, refetch } = useQuery({
    queryKey: [...formKey(project, id), 'version', number],
    queryFn: () => formsApi(project).published(id, number),
    staleTime: Number.POSITIVE_INFINITY, // It never changes.
  });
  if (!data) return error ? <Fault error={error} again={refetch} /> : <Loading />;
  return (
    <>
      <h2 className="mt-6 mb-2">{w.version(number)}</h2>
      <Reading definition={data.definition} serves={data.serves} parts={parts} />
    </>
  );
}

function Versions({ project, shown }: { project: string; shown: Instrument }) {
  if (!shown.published.length) return null;
  return (
    <section aria-labelledby="versions" className="mt-10">
      <h2 id="versions">
        <Titled of={w.versions} />
      </h2>
      <ul className="max-w-prose">
        {shown.published.map((one) => (
          <li key={one.number} className="border-b border-raised py-2">
            <Link
              href={formPath(project, shown.id, `/versions/${one.number}`)}
              className="inline-flex min-h-11 items-center"
            >
              {w.look(one.number)}
            </Link>
            <p className="text-small text-dust">
              <span aria-hidden="true" className="text-clear">
                ●{' '}
              </span>
              {w.publishedOn(showTime(one.published_at))}
              {one.retired_at && ` · ${w.retired}`}
            </p>
          </li>
        ))}
      </ul>
    </section>
  );
}
