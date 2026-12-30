'use client';

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import Link from 'next/link';
import { useState } from 'react';
import { AreaHead, Brief } from '@/components/area-head';
import { Button, Titled } from '@/components/button';
import { Frame } from '@/components/frame';
import { useSaid } from '@/components/said';
import { Fault, isMissing, Loading, Missing } from '@/components/states';
import { Refusal } from '@/lib/api';
import { type FormKind, formPath, formsApi, formsKey, type InstrumentLine } from '@/lib/forms';
import { isLook } from '@/lib/look';
import { words } from '@/lib/words';
import { NewForm } from './new-form';

const w = words.forms;
const KINDS = Object.keys(w.kinds) as FormKind[];

export function LoadoutPage({ project }: { project: string }) {
  return <Frame>{() => <Desk project={project} />}</Frame>;
}

function Desk({ project }: { project: string }) {
  const looking = isLook(project);
  const calls = formsApi(project);
  const store = useQueryClient();
  const { say, shown } = useSaid();
  const [making, setMaking] = useState(false);
  const { data, error, refetch } = useQuery({ queryKey: formsKey(project), queryFn: calls.every });
  const shelve = useMutation({
    mutationFn: (one: InstrumentLine) =>
      one.archived_at ? calls.bringBack(one.id) : calls.putAway(one.id),
    onSuccess: async (_, one) => {
      await store.invalidateQueries({ queryKey: formsKey(project) });
      say(one.archived_at ? w.isBack(one.title) : w.isAway(one.title));
    },
    onError: (problem) => {
      if (!(problem instanceof Refusal)) throw problem;
      say(problem.inFull, { bad: true });
    },
  });
  if (isMissing(error)) return <Missing back={looking ? '/admin/people' : '/home'} />;
  if (!data) return error ? <Fault error={error} again={refetch} /> : <Loading />;
  const here = data.filter((one) => !one.archived_at);
  const away = data.filter((one) => one.archived_at);
  const list = (items: InstrumentLine[]) => (
    <ul>
      {items.map((one) => (
        <Line
          key={one.id}
          project={project}
          form={one}
          store={looking ? undefined : () => shelve.mutate(one)}
          busy={shelve.isPending && shelve.variables?.id === one.id}
        />
      ))}
    </ul>
  );
  return (
    <>
      <AreaHead area="loadout">
        {!looking && !making && (
          <Button
            label={w.make}
            kind={here.length ? 'quiet' : 'main'}
            onClick={() => setMaking(true)}
          />
        )}
      </AreaHead>
      {!looking && <Brief>{w.help}</Brief>}
      {shown}
      {making && <NewForm project={project} close={() => setMaking(false)} />}
      {!data.length && !making && (
        <p>
          {looking ? (
            w.noneThere
          ) : (
            <>
              <strong>{w.none}</strong> {w.noneBody}
            </>
          )}
        </p>
      )}
      {KINDS.map((kind) => {
        const items = here.filter((one) => one.kind === kind);
        return (
          items.length > 0 && (
            <section key={kind} aria-labelledby={kind} className="mt-8">
              <h2 id={kind}>
                <Titled of={w.kinds[kind]} />
              </h2>
              {list(items)}
            </section>
          )
        );
      })}
      {away.length > 0 && (
        <section aria-labelledby="stored" className="mt-10">
          <h2 id="stored">
            <Titled of={w.stored} />
          </h2>
          {list(away)}
        </section>
      )}
    </>
  );
}

function Line({
  project,
  form,
  store,
  busy,
}: {
  project: string;
  form: InstrumentLine;
  store?: () => void;
  busy: boolean;
}) {
  const { title, archived_at, draft_number, published_number } = form;
  const state = [
    archived_at && w.state.away,
    draft_number && w.state.draft(draft_number),
    published_number && w.state.published(published_number),
  ].filter(Boolean);
  return (
    <li className="flex flex-wrap items-center justify-between gap-x-6 gap-y-1 border-b border-raised py-2">
      <div className="min-w-0 flex-1 basis-60">
        <Link
          href={formPath(project, form.id)}
          className="inline-flex min-h-11 items-center font-semibold"
        >
          {title}
        </Link>
        <p className="text-small text-dust">
          <span aria-hidden="true" className={draft_number ? 'text-brass' : 'text-clear'}>
            {draft_number ? '▸ ' : '● '}
          </span>
          {state.join(' · ')}
        </p>
      </div>
      {store && (
        <Button
          kind="quiet"
          label={archived_at ? w.bringBack : w.putAway}
          aria-label={archived_at ? w.bringBackOf(title) : w.putAwayOf(title)}
          busy={busy}
          onClick={store}
        />
      )}
    </li>
  );
}
