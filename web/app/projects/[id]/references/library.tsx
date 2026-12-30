'use client';

import { useQuery } from '@tanstack/react-query';
import { useEffect, useRef, useState } from 'react';
import { AreaHead, Brief } from '@/components/area-head';
import { Button, Titled } from '@/components/button';
import { useAddress } from '@/components/documents';
import { Field } from '@/components/form';
import { Frame } from '@/components/frame';
import { useSaid } from '@/components/said';
import { Standing } from '@/components/standing';
import { Fault, isMissing, Loading, Missing } from '@/components/states';
import { isLook } from '@/lib/look';
import {
  isChecking,
  type Library,
  libraryKey,
  lineOf,
  matching,
  needsLook,
  type Source,
  sourcesApi,
} from '@/lib/sources';
import { words } from '@/lib/words';
import { AddSource } from './add-source';
import { OneSource } from './one-source';

const w = words.sources;

export function SourcesPage({ project }: { project: string }) {
  return <Frame>{() => <Desk project={project} />}</Frame>;
}

function Desk({ project }: { project: string }) {
  const looking = isLook(project);
  const { get, go } = useAddress();
  const { data, error, refetch } = useQuery({
    queryKey: libraryKey(project),
    queryFn: () => sourcesApi(project).every(),
    refetchInterval: ({ state }) => (isChecking(state.data) ? 2000 : false),
  });
  const { say, shown } = useSaid();
  const [adding, setAdding] = useState(false);
  const list = useRef<HTMLDivElement>(null);
  const back = useRef('');
  const chosen = get('source');
  // The focus goes back to the line that was opened.
  useEffect(() => {
    if (chosen) back.current = chosen;
    else if (back.current) {
      list.current?.querySelector<HTMLElement>(`[data-source="${back.current}"]`)?.focus();
      back.current = '';
    }
  }, [chosen]);
  if (isMissing(error)) return <Missing back={looking ? '/admin/people' : '/home'} />;
  if (!data) return error ? <Fault error={error} again={refetch} /> : <Loading />;
  const open = data.items.find((one) => one.id === chosen);
  if (chosen) {
    return (
      <>
        <AreaHead area="sources" />
        {shown}
        {open ? (
          <OneSource
            key={open.id}
            project={project}
            source={open}
            say={say}
            back={() => {
              say(''); // What was said is about the source that is left now.
              go({ source: undefined });
            }}
          />
        ) : (
          <>
            <p className="mb-4">{w.one.gone}</p>
            <Button
              kind="quiet"
              label={w.one.back}
              onClick={() => {
                say('');
                go({ source: undefined });
              }}
            />
          </>
        )}
      </>
    );
  }
  const { items } = data;
  return (
    <>
      <AreaHead area="sources">
        {!looking && !adding && (
          <Button
            label={w.add}
            kind={items.length ? 'quiet' : 'main'}
            onClick={() => setAdding(true)}
          />
        )}
      </AreaHead>
      {!looking && <Brief>{w.help}</Brief>}
      {shown}
      {adding && (
        <AddSource
          project={project}
          sources={items}
          say={say}
          open={(source) => go({ source })}
          close={() => setAdding(false)}
        />
      )}
      <div ref={list}>
        {items.length ? (
          <Lines
            items={items}
            looking={looking}
            project={project}
            open={(source) => go({ source })}
          />
        ) : (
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
      </div>
      <Coverage library={data} />
    </>
  );
}

function Lines({
  items,
  looking,
  project,
  open,
}: {
  items: Source[];
  looking: boolean;
  project: string;
  open: (id: string) => void;
}) {
  const [text, setText] = useState('');
  const found = matching(items, text);
  return (
    <section aria-labelledby="sources">
      <h2 id="sources">
        <Titled of={looking ? w.listThere : w.list} />
      </h2>
      <p className="text-dust">{w.counts(items.length, items.filter(needsLook).length)}</p>
      {items.length > 5 && (
        <div className="mt-3 max-w-xl">
          <Field
            id="find"
            type="search"
            label={w.find}
            hint={w.findHint}
            value={text}
            onChange={(e) => setText(e.target.value)}
          />
        </div>
      )}
      {!found.length && (
        <div role="status">
          <p className="mb-3">{w.nothing(text.trim())}</p>
          <Button kind="quiet" label={w.clear} onClick={() => setText('')} />
        </div>
      )}
      <ul className={`mt-3 ${found.length ? 'border-t border-raised' : ''}`}>
        {found.map((one) => (
          <li key={one.id} className="border-b border-raised">
            <button
              type="button"
              data-source={one.id}
              onClick={() => open(one.id)}
              className="block min-h-12 w-full cursor-pointer px-3 py-3 text-left hover:bg-panel"
            >
              <span className="block font-semibold text-intel underline">{one.details.title}</span>
              <span className="block text-small text-dust">{lineOf(one.details)}</span>
              <Standing of={one} project={project} />
            </button>
          </li>
        ))}
      </ul>
    </section>
  );
}

const PLACES = ['worldwide', 'regional', 'tanzanian', 'unplaced'] as const;

/** For each objective, how many sources it has from the whole world down to Tanzania. */
function Coverage({ library: { coverage } }: { library: Library }) {
  if (!coverage.length) return null;
  const c = w.coverage;
  return (
    <section aria-labelledby="coverage" className="mt-10 border-t border-raised pt-6">
      <h2 id="coverage">
        <Titled of={c.title} />
      </h2>
      <p className="my-3 max-w-prose">{c.help}</p>
      <ul>
        {coverage.map((one) => (
          <li key={one.objective_id} className="mb-4 bg-panel p-4">
            <p className="font-semibold">{one.objective}</p>
            <p>{c.total(one.sources)}</p>
            <dl className="mt-1 flex flex-wrap gap-x-6 text-small">
              {PLACES.map((place) => (
                <div key={place} className="flex gap-2">
                  <dt className="text-dust">{c[place]}</dt>
                  <dd className="font-semibold">{one[place]}</dd>
                </div>
              ))}
            </dl>
          </li>
        ))}
      </ul>
    </section>
  );
}
