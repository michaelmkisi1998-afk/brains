'use client';

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import Link from 'next/link';
import { useEffect, useRef, useState } from 'react';
import { Notice } from '@/components/area-head';
import { Button, linkLook, Titled, TwoLines } from '@/components/button';
import { ForDocument } from '@/components/documents';
import { Frame } from '@/components/frame';
import { aiKey, NeedsAi } from '@/components/needs-ai';
import { SourceSays } from '@/components/source-says';
import { Fault, Loading } from '@/components/states';
import { Refusal } from '@/lib/api';
import { type DocumentShown, editorPath } from '@/lib/documents';
import { isLook } from '@/lib/look';
import { play } from '@/lib/sound';
import {
  byId,
  type Claim,
  type Claims,
  claimsKey,
  libraryKey,
  type Source,
  showClaims,
  sourcesApi,
  startClaims,
  toPutRight,
  unseen,
  wasChecked,
} from '@/lib/sources';
import { words } from '@/lib/words';

const w = words.claims;

export function ClaimsPage({ project }: { project: string }) {
  return (
    <Frame>
      {() => (
        <ForDocument project={project} area="claims" help={w.help}>
          {(document) => <Desk key={document.id} project={project} document={document} />}
        </ForDocument>
      )}
    </Frame>
  );
}

function Desk({ project, document }: { project: string; document: DocumentShown }) {
  const looking = isLook(project);
  const store = useQueryClient();
  const key = claimsKey(project, document.id);
  const { data, error, refetch } = useQuery({
    queryKey: key,
    queryFn: () => showClaims(project, document.id),
    refetchInterval: ({ state }) => (state.data?.checking ? 2000 : false),
  });
  const library = useQuery({
    queryKey: libraryKey(project),
    queryFn: () => sourcesApi(project).every(),
  });
  const run = useMutation({
    networkMode: 'always',
    mutationFn: () => startClaims(project, document.id),
    onSuccess: (now) => store.setQueryData(key, now),
    onError: () => store.invalidateQueries({ queryKey: aiKey }),
  });
  const busy = !!data?.checking;
  const before = useRef(busy);
  useEffect(() => {
    if (before.current && !busy) {
      play(data?.failed ? 'error' : 'comms');
      store.invalidateQueries({ queryKey: libraryKey(project) }); // It may have read a PDF.
    }
    before.current = busy;
  }, [busy, data, store, project]);
  if (!data) return error ? <Fault error={error} again={refetch} /> : <Loading />;
  if (!data.claims.length) {
    return (
      <>
        <p className="mb-4 max-w-prose">{looking ? w.noneThere : w.none}</p>
        {!looking && (
          <Link href={editorPath(project, document.id)} className={linkLook()}>
            <TwoLines of={w.write} />
          </Link>
        )}
      </>
    );
  }
  const sources = byId(library.data);
  const checked = wasChecked(data);
  const news = checked ? unseen(data, sources) : 0;
  return (
    <>
      {!looking && !busy && (
        <div className="mb-4">
          <NeedsAi>
            <Button
              label={checked ? w.again : w.run}
              kind={checked && !news && !data.failed ? 'quiet' : 'main'}
              busy={run.isPending}
              onClick={() => run.mutate()}
            />
          </NeedsAi>
        </div>
      )}
      {run.error instanceof Refusal && (
        <Notice tone="alert" role="alert">
          {run.error.inFull}
        </Notice>
      )}
      <div role="status">
        <State claims={data} sources={sources} checked={checked} news={news} looking={looking} />
      </div>
      <List project={project} document={document.id} claims={data.claims} sources={sources} />
    </>
  );
}

function State({
  claims: { checking, failed, claims },
  sources,
  checked,
  news,
  looking,
}: {
  claims: Claims;
  sources: Map<string, Source>;
  checked: boolean;
  news: number;
  looking: boolean;
}) {
  if (checking) {
    return (
      <Notice>
        <p className="font-semibold">{w.working}</p>
        <p>{looking ? w.workingThere : w.workingBody}</p>
      </Notice>
    );
  }
  return (
    <>
      {failed && (
        <Notice tone="alert">
          <p className="font-semibold text-alert">
            <span aria-hidden="true">▲ </span>
            {w.failed}
          </p>
          <p>{failed}</p>
        </Notice>
      )}
      {!checked && !failed && <p className="mb-4">{w.never}</p>}
      {news > 0 && !failed && <Notice>{w.changed(news)}</Notice>}
      {checked && !failed && !claims.some((one) => toPutRight(one, sources)) && (
        <Notice tone="clear">
          <h2>{w.clear}</h2>
          <p>{w.clearBody}</p>
        </Notice>
      )}
    </>
  );
}

type Shown = keyof typeof w.filters;

/** The sentences that wait to be put right come first, and none of them can be waved away. */
function List({
  project,
  document,
  claims,
  sources,
}: {
  project: string;
  document: string;
  claims: Claim[];
  sources: Map<string, Source>;
}) {
  const wrong = claims.filter((one) => toPutRight(one, sources));
  const groups: Record<Shown, Claim[]> = {
    wrong,
    right: claims.filter((one) => !wrong.includes(one)),
  };
  const [chosen, setChosen] = useState<Shown>();
  const filter = chosen ?? (wrong.length ? 'wrong' : 'right');
  return (
    <section aria-labelledby="claims">
      <h2 id="claims">
        <Titled of={w.list} />
      </h2>
      <fieldset className="my-4">
        <legend className="sr-only">{w.show}</legend>
        <div className="flex flex-wrap gap-2">
          {(['wrong', 'right'] as const).map((one) => (
            <label
              key={one}
              className="flex min-h-12 cursor-pointer items-center gap-2 border border-line px-3 hover:bg-raised has-checked:border-brass has-checked:bg-raised has-focus-visible:outline-3 has-focus-visible:outline-offset-2 has-focus-visible:outline-brass"
            >
              <input
                type="radio"
                name="shown"
                className="size-4 shrink-0 accent-brass"
                checked={filter === one}
                onChange={() => setChosen(one)}
              />
              {w.filters[one]} {groups[one].length}
            </label>
          ))}
        </div>
      </fieldset>
      {!groups[filter].length && <p>{w.nothing[filter]}</p>}
      <ul>
        {groups[filter].map((one) => (
          <li
            key={`${one.section_id}${one.cite_id}`}
            className={`mb-4 border-l-[3px] bg-panel p-4 sm:p-6 ${filter === 'wrong' ? 'border-brass' : 'border-clear'}`}
          >
            <article aria-label={one.claim} className="grid gap-x-8 gap-y-4 md:grid-cols-2">
              <div className="min-w-0">
                <p className="text-small text-dust">
                  {isLook(project) ? w.sentenceThere : w.sentence} · {one.section_name}
                </p>
                <blockquote>{one.claim}</blockquote>
                <p className="mt-2">
                  <Link
                    href={`${editorPath(project, document)}#${one.section_id}`}
                    aria-label={`${w.open}: ${one.section_name}`}
                    className="inline-flex min-h-6 items-center"
                  >
                    {w.open}
                  </Link>
                </p>
              </div>
              <ul className="min-w-0">
                {one.sources.map((says) => (
                  <li key={says.reference_id} className="mb-4 last:mb-0">
                    <SourceSays
                      project={project}
                      says={says}
                      source={sources.get(says.reference_id)}
                    />
                  </li>
                ))}
              </ul>
            </article>
          </li>
        ))}
      </ul>
    </section>
  );
}
