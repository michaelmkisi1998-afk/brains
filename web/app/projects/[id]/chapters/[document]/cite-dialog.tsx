'use client';

import { useQuery } from '@tanstack/react-query';
import Link from 'next/link';
import { useLayoutEffect, useRef, useState } from 'react';
import { Button, linkLook, Titled, TwoLines } from '@/components/button';
import { type Errors, Field, Problems, useSend } from '@/components/form';
import { SourceSays } from '@/components/source-says';
import { Standing } from '@/components/standing';
import { Fault, Loading } from '@/components/states';
import { areaPath } from '@/lib/areas';
import type { Cite } from '@/lib/blocks';
import {
  byId,
  claimsKey,
  libraryKey,
  lineOf,
  matching,
  type Source,
  showClaims,
  sourcesApi,
} from '@/lib/sources';
import { words } from '@/lib/words';

const w = words.cites;
const MOST = 8;

/** Chooses the sources of one citation. How it looks in the text is worked out by BRAINS. */
export function CiteDialog({
  project,
  document,
  cite,
  save,
  remove,
  close,
}: {
  project: string;
  document: string;
  /** The one to change, or nothing for a new one. */
  cite?: Cite;
  save: (cite: Cite) => void;
  remove: () => void;
  close: () => void;
}) {
  const [chosen, setChosen] = useState(cite?.sources ?? []);
  const [narrative, setNarrative] = useState(cite?.narrative ?? false);
  const [text, setText] = useState('');
  const box = useRef<HTMLDialogElement>(null);
  useLayoutEffect(() => {
    const dialog = box.current;
    dialog?.showModal();
    return () => dialog?.close(); // Gives the focus back to where it was.
  }, []);
  const { data, error, refetch } = useQuery({
    queryKey: libraryKey(project),
    queryFn: () => sourcesApi(project).every(),
  });
  const claims = useQuery({
    queryKey: claimsKey(project, document),
    queryFn: () => showClaims(project, document),
    enabled: !!cite,
  });
  const says = claims.data?.claims.find((one) => one.cite_id === cite?.id);
  const here = byId(data);
  const form = useSend(
    (): Errors => (chosen.length ? {} : { 'cite-find': w.noneChosen }),
    async () =>
      save({
        id: cite?.id ?? crypto.randomUUID(),
        sources: chosen.map((one) => ({ ...one, locator: one.locator.trim() })),
        narrative,
      }),
  );
  const found = matching(data?.items ?? [], text).filter(
    (one) => !chosen.some((source) => source.reference_id === one.id),
  );
  const pick = ({ id }: Source) => {
    setChosen([...chosen, { reference_id: id, locator: '' }]);
    setText('');
    box.current?.querySelector<HTMLInputElement>('#cite-find')?.focus();
  };
  return (
    <dialog
      ref={box}
      aria-labelledby="citing"
      onCancel={(e) => {
        e.preventDefault();
        close();
      }}
      className="m-auto w-full max-w-2xl border-t-[3px] border-brass bg-panel p-4 text-bone backdrop:bg-night/80 sm:p-6"
    >
      <form noValidate onSubmit={form.submit}>
        <h2 id="citing">
          <Titled of={cite ? w.changeTitle : w.addTitle} />
        </h2>
        <p className="my-3">{w.look}</p>
        <Problems form={form} />
        {error ? <Fault error={error} again={refetch} /> : !data && <Loading />}
        {chosen.length > 0 && (
          <section aria-label={w.chosen}>
            <h3 className="font-semibold">{w.chosen}</h3>
            <ul>
              {chosen.map(({ reference_id, locator }, n) => {
                const source = here.get(reference_id);
                const title = source?.details.title ?? (data ? w.gone : '');
                return (
                  <li key={reference_id} className="my-3 border-l-[3px] border-brass pl-3">
                    <p className="font-semibold">{title}</p>
                    {source && (
                      <>
                        <p className="text-small text-dust">{lineOf(source.details)}</p>
                        <Standing of={source} project={project} />
                      </>
                    )}
                    <div className="mt-2 flex flex-wrap items-end gap-x-3">
                      <div className="min-w-0 flex-1 basis-60">
                        <Field
                          id={`place-${n}`}
                          label={w.place}
                          plain={words.optional}
                          hint={w.placeHint}
                          maxLength={100}
                          value={locator}
                          onChange={(e) =>
                            setChosen(
                              chosen.map((one, at) =>
                                at === n ? { ...one, locator: e.target.value } : one,
                              ),
                            )
                          }
                        />
                      </div>
                      <Button
                        kind="quiet"
                        className="mb-4"
                        label={w.drop}
                        aria-label={`${w.drop}: ${title}`}
                        onClick={() => setChosen(chosen.filter((_, at) => at !== n))}
                      />
                    </div>
                  </li>
                );
              })}
            </ul>
          </section>
        )}
        {data?.items.length === 0 && (
          <>
            <p className="mb-3">{w.empty}</p>
            <Link href={areaPath(project, 'sources')} className={`${linkLook('quiet')} mb-4`}>
              <TwoLines of={w.library} />
            </Link>
          </>
        )}
        {!!data?.items.length && chosen.length < 20 && (
          <div className="mb-4">
            <Field
              id="cite-find"
              label={w.pick}
              hint={words.sources.findHint}
              value={text}
              autoComplete="off"
              onChange={(e) => setText(e.target.value)}
              onKeyDown={(e) => {
                if (e.key !== 'Enter' || !text.trim()) return;
                e.preventDefault(); // It means “this one”, not “I am done”.
                if (found[0]) pick(found[0]);
              }}
              error={form.errors['cite-find']}
            />
            {!found.length && text.trim() && (
              <p role="status">{words.sources.nothing(text.trim())}</p>
            )}
            <ul className="border-t border-raised">
              {found.slice(0, MOST).map((source) => (
                <li
                  key={source.id}
                  className="flex flex-wrap items-center justify-between gap-x-4 gap-y-2 border-b border-raised py-2"
                >
                  <div className="min-w-0 flex-1 basis-60">
                    <p>{source.details.title}</p>
                    <p className="text-small text-dust">{lineOf(source.details)}</p>
                    <Standing of={source} project={project} />
                  </div>
                  <Button
                    kind="quiet"
                    label={w.add}
                    aria-label={`${w.add}: ${source.details.title}`}
                    onClick={() => pick(source)}
                  />
                </li>
              ))}
            </ul>
            {found.length > MOST && (
              <p className="mt-2 text-small text-dust">{w.more(found.length - MOST)}</p>
            )}
          </div>
        )}
        {(chosen.length > 0 || !!data?.items.length) && (
          <label className="mb-4 flex min-h-12 cursor-pointer items-start gap-3">
            <input
              type="checkbox"
              checked={narrative}
              onChange={(e) => setNarrative(e.target.checked)}
              className="mt-1 size-6 shrink-0 accent-brass"
            />
            <span>
              {w.narrative}
              <span className="block text-small text-dust">{w.narrativeHint}</span>
            </span>
          </label>
        )}
        {says && (
          <details className="mb-4 border-y border-raised">
            <summary className="min-h-12 cursor-pointer py-3 font-semibold">
              {w.says.join(' · ')}
            </summary>
            <blockquote className="mb-3">{says.claim}</blockquote>
            {says.sources.map((one) => (
              <div key={one.reference_id} className="mb-4">
                <SourceSays project={project} says={one} source={here.get(one.reference_id)} />
              </div>
            ))}
          </details>
        )}
        <div className="flex flex-wrap gap-2">
          {(cite || !!data?.items.length) && (
            <Button type="submit" label={cite ? w.save : w.put} busy={form.busy} />
          )}
          {cite && <Button kind="quiet" label={w.remove} onClick={remove} />}
          <Button kind="quiet" label={w.cancel} data-sound="back" onClick={close} />
        </div>
      </form>
    </dialog>
  );
}
