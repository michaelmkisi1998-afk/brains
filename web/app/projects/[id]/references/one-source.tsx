'use client';

import { useMutation, useQueries, useQuery, useQueryClient } from '@tanstack/react-query';
import Link from 'next/link';
import { type ReactNode, useEffect, useRef, useState } from 'react';
import { Notice } from '@/components/area-head';
import { Button, Titled } from '@/components/button';
import { Choice, Problems, useSend } from '@/components/form';
import type { Say } from '@/components/said';
import { Standing } from '@/components/standing';
import { Refusal } from '@/lib/api';
import { downloadFile, editorPath, everyDocument } from '@/lib/documents';
import { isLook } from '@/lib/look';
import { namesOf, short, studyApi, studyKey } from '@/lib/research';
import {
  claimsKey,
  doiLink,
  libraryKey,
  lineOf,
  type Region,
  type Source,
  showClaims,
  sourcesApi,
  webLink,
} from '@/lib/sources';
import type { Progress } from '@/lib/upload';
import { showTime, words } from '@/lib/words';
import { Silent } from './add-source';
import { PdfField, pdfProblem, SendingPdf, usePdf } from './pdf';
import { SourceForm } from './source-form';

const w = words.sources.one;
type Shared = { project: string; source: Source; say: Say };

/** Everything about one source: whether it is real, what BRAINS can read, and what it is for. */
export function OneSource({ back, ...shared }: Shared & { back: () => void }) {
  const { project, source, say } = shared;
  const looking = isLook(project);
  const { details } = source;
  const [editing, setEditing] = useState(false);
  const [removing, setRemoving] = useState(false);
  const title = useRef<HTMLHeadingElement>(null);
  const cited = useCited(project, source.id);
  useEffect(() => title.current?.focus(), []);
  return (
    <article aria-labelledby="source">
      <button
        type="button"
        onClick={back}
        className="mb-2 min-h-12 cursor-pointer text-intel underline"
      >
        <span aria-hidden="true">‹ </span>
        {w.back}
      </button>
      <h2
        id="source"
        ref={title}
        tabIndex={-1}
        className="font-sans! text-heading! normal-case! outline-none"
      >
        {details.title}
      </h2>
      <p className="text-dust">
        {words.sources.form.types[details.type]} · {lineOf(details)}
      </p>
      <p className="flex flex-wrap gap-x-6">
        {details.doi && <Out to={doiLink(details.doi)}>{`${w.doi}: ${details.doi}`}</Out>}
        {webLink(details.url) && <Out to={details.url}>{w.web}</Out>}
      </p>
      {source.retracted && (
        <div className="mt-4">
          <Notice tone="alert">
            <p className="font-semibold text-alert">
              <span aria-hidden="true">◆ </span>
              {words.sources.retractedTitle}
            </p>
            <p>{words.sources.retractedBody}</p>
          </Notice>
        </div>
      )}
      {editing ? (
        <div className="my-6 border-t-[3px] border-brass bg-panel p-4 sm:p-6">
          <SourceForm
            project={project}
            source={source}
            done={(_, said) => {
              setEditing(false);
              say(said);
            }}
            close={() => setEditing(false)}
          />
        </div>
      ) : (
        !looking && (
          <div className="mt-4 flex flex-wrap gap-2">
            <Button kind="quiet" label={w.edit} onClick={() => setEditing(true)} />
            {!removing && (
              <Button kind="quiet" label={w.remove} onClick={() => setRemoving(true)} />
            )}
          </div>
        )
      )}
      {removing && (
        <Remove
          {...shared}
          places={cited.places?.length}
          back={back}
          close={() => setRemoving(false)}
        />
      )}
      <Real {...shared} looking={looking} />
      <Reads {...shared} looking={looking} />
      <Use {...shared} looking={looking} />
      <Part title={looking ? w.citedThere : w.cited}>
        {cited.places?.length === 0 && <p>{looking ? w.notCitedThere : w.notCited}</p>}
        {cited.unknown && <p>{w.citedUnknown}</p>}
        <ul>
          {cited.places?.map((one) => (
            <li key={`${one.section}${one.cite}`} className="mb-3">
              <Link
                href={`${editorPath(project, one.document)}#${one.section}`}
                className="inline-flex min-h-6 items-center"
              >
                {one.name}
              </Link>
              <blockquote className="border-l-2 border-line pl-3">{one.claim}</blockquote>
            </li>
          ))}
        </ul>
      </Part>
    </article>
  );
}

const Out = ({ to, children }: { to: string; children: string }) => (
  <a href={to} target="_blank" rel="noreferrer" className="inline-flex min-h-12 items-center">
    {children}
  </a>
);

const Part = ({
  title: [name, plain],
  children,
}: {
  title: readonly [string, string];
  children: ReactNode;
}) => (
  <section aria-label={`${name}, ${plain}`} className="mt-8 border-t border-raised pt-5">
    <h3 className="mb-3 font-label text-heading font-semibold uppercase">
      <Titled of={[name, plain]} />
    </h3>
    {children}
  </section>
);

/** Every sentence of every document that leans on this source. `unknown` if one did not answer. */
function useCited(project: string, id: string) {
  const { data: documents, error } = useQuery({
    queryKey: ['projects', project, 'documents'],
    queryFn: () => everyDocument(project),
  });
  const ready = documents?.filter(
    (one) => one.parse_status !== 'queued' && one.parse_status !== 'failed',
  );
  const all = useQueries({
    queries: (ready ?? []).map((one) => ({
      queryKey: claimsKey(project, one.id),
      queryFn: () => showClaims(project, one.id),
      staleTime: 0,
    })),
  });
  if (error || all.some((one) => one.error)) return { unknown: true };
  if (!ready || all.some((one) => !one.data)) return { unknown: false };
  return {
    unknown: false,
    places: ready.flatMap((document, n) =>
      (all[n]?.data?.claims ?? [])
        .filter((claim) => claim.sources.some((says) => says.reference_id === id))
        .map((claim) => ({
          document: document.id,
          section: claim.section_id,
          cite: claim.cite_id,
          name: ready.length > 1 ? `${document.title}: ${claim.section_name}` : claim.section_name,
          claim: claim.claim,
        })),
    ),
  };
}

/** One change to this source, with what to say after it. The page then shows the newest one. */
function useAct({ project, say }: Shared) {
  const store = useQueryClient();
  return useMutation({
    networkMode: 'always',
    mutationFn: ({ work }: { work: () => Promise<unknown>; says: string }) => work(),
    onSettled: () => store.invalidateQueries({ queryKey: libraryKey(project) }),
    onSuccess: (_, { says }) => say(says),
    onError: (problem) =>
      say(problem instanceof Refusal ? problem.inFull : problem.message, { bad: true }),
  });
}

function Real({ looking, ...shared }: Shared & { looking: boolean }) {
  const { project, source } = shared;
  const act = useAct(shared);
  const calls = sourcesApi(project);
  const busy = source.checking === 'checking';
  const { real } = source;
  return (
    <Part title={w.real}>
      <div role="status">
        <Standing of={source} project={project} />
        {busy ? (
          <p>{w.checking}</p>
        ) : (
          <>
            {source.checking === 'failed' && <p className="text-alert">{w.failed}</p>}
            <p className="max-w-prose">{source.explanation ?? w.never}</p>
          </>
        )}
      </div>
      {source.checked_at && (
        <p className="mb-3 text-small text-dust">{w.on(showTime(source.checked_at))}</p>
      )}
      {!busy && <Silent missing={source.missing} />}
      {!busy && source.differences.length > 0 && (
        <div className="mb-4 bg-panel p-4">
          <h4 className="font-semibold">{w.differs}</h4>
          <ul>
            {source.differences.map(({ fact, yours, theirs }) => (
              <li key={fact} className="mt-3">
                <p className="font-semibold">{w.facts[fact]}</p>
                <dl className="grid gap-x-6 sm:grid-cols-2">
                  <div>
                    <dt className="text-small text-dust">{w.yours}</dt>
                    <dd>{yours}</dd>
                  </div>
                  <div>
                    <dt className="text-small text-dust">{w.theirs}</dt>
                    <dd>{theirs}</dd>
                  </div>
                </dl>
              </li>
            ))}
          </ul>
          {!looking && real && (
            <div className="mt-4">
              <p className="mb-2 text-small text-dust">{w.takeHint}</p>
              <Button
                label={w.take}
                busy={act.isPending}
                onClick={() => act.mutate({ work: () => calls.takeReal(source.id), says: w.took })}
              />
            </div>
          )}
        </div>
      )}
      {!looking && !busy && (
        <Button
          kind="quiet"
          label={w.again}
          busy={act.isPending}
          onClick={() => act.mutate({ work: () => calls.check(source.id), says: w.asked })}
        />
      )}
    </Part>
  );
}

function Reads({ looking, ...shared }: Shared & { looking: boolean }) {
  const { project, source, say } = shared;
  const act = useAct(shared);
  const send = usePdf(project);
  const store = useQueryClient();
  const [sending, setSending] = useState<Progress>();
  const [problem, setProblem] = useState<string>();
  const { access_level, file_id, abstract, verification } = source;
  const copy = webLink(source.open_copy);
  async function choose(file: File) {
    const fault = pdfProblem(file);
    setProblem(fault);
    if (fault) return;
    const why = await send(source.id, file, setSending);
    setSending(undefined);
    setProblem(why);
    await store.invalidateQueries({ queryKey: libraryKey(project) });
    if (!why) say(w.pdfSaved);
  }
  const unlisted = verification === 'not_found' || verification === 'unverified';
  return (
    <Part title={w.reads}>
      <p className="mb-3 max-w-prose">
        {file_id && access_level !== 'full_text'
          ? w.sent
          : looking && access_level === 'abstract'
            ? w.abstractThere
            : w.levels[access_level]}
      </p>
      {/* Until the source is confirmed, the abstract may belong to another work. */}
      {abstract && access_level !== 'metadata' && (
        <details className="mb-3">
          <summary className="min-h-12 cursor-pointer py-3 font-semibold">{w.abstract}</summary>
          <p className="max-w-prose">{abstract}</p>
        </details>
      )}
      <div className="mb-3 flex flex-wrap items-center gap-x-4 gap-y-2">
        {file_id && (
          <Button
            kind="quiet"
            label={w.pdf}
            onClick={() =>
              downloadFile(project, file_id).catch((error) =>
                say(error instanceof Refusal ? error.inFull : words.errors.title, { bad: true }),
              )
            }
          />
        )}
        {copy && <Out to={copy}>{w.openCopy}</Out>}
      </div>
      {!looking && (
        <>
          {sending && <SendingPdf progress={sending} />}
          <PdfField
            choose={choose}
            error={problem}
            label={file_id ? w.replace : w.send}
            busy={!!sending}
          />
          {unlisted && source.checking !== 'checking' && (
            <div className="mt-4 max-w-prose border-l-2 border-line pl-4">
              <p className="mb-2">{w.haveHint}</p>
              <Button
                kind="quiet"
                label={w.have}
                busy={act.isPending}
                onClick={() =>
                  act.mutate({
                    work: () => sourcesApi(project).held(source.id, null),
                    says: w.marked,
                  })
                }
              />
            </div>
          )}
        </>
      )}
    </Part>
  );
}

/** Where the study was done, and which objectives lean on it. */
function Use({ looking, project, source, say }: Shared & { looking: boolean }) {
  // Only what was chosen here. A check that ends meanwhile may still fill in the rest.
  const [mine, setMine] = useState<{ region?: Region | ''; objectives?: string[] }>({});
  const region = mine.region ?? source.region ?? '';
  const objectives = mine.objectives ?? source.objective_ids;
  const setObjectives = (some: string[]) => setMine({ ...mine, objectives: some });
  const store = useQueryClient();
  const { data } = useQuery({
    queryKey: studyKey(project),
    queryFn: () => studyApi(project).show(),
  });
  const parts = data?.components.filter((one) => one.kind === 'objective') ?? [];
  const names = namesOf(data?.components ?? []);
  const fresh = () => store.invalidateQueries({ queryKey: libraryKey(project) });
  const form = useSend(
    () => ({}),
    async () => {
      const body = { details: source.details, region: region || null, objective_ids: objectives };
      try {
        await sourcesApi(project).change(source.id, body, source.row_version);
      } catch (problem) {
        if (problem instanceof Refusal && problem.status === 412) await fresh();
        throw problem;
      }
      await fresh();
      setMine({});
      say(w.savedUse);
    },
  );
  if (looking) {
    const linked = parts.filter((one) => source.objective_ids.includes(one.id));
    return (
      <Part title={w.use}>
        <p>
          <span className="text-dust">{w.region}: </span>
          {source.region ? w.regions[source.region] : w.noRegion}
        </p>
        {linked.length ? (
          <ul className="list-disc pl-6">
            {linked.map((one) => (
              <li key={one.id}>{one.content}</li>
            ))}
          </ul>
        ) : (
          <p>{w.noObjectivesThere}</p>
        )}
      </Part>
    );
  }
  return (
    <Part title={w.use}>
      <form noValidate onSubmit={form.submit} className="max-w-2xl">
        <Problems form={form} />
        <Choice
          id="region"
          label={<span className="font-semibold">{w.region}</span>}
          empty={w.noRegion}
          options={w.regions}
          value={region}
          onChange={(e) => setMine({ ...mine, region: e.target.value as Region | '' })}
        />
        <fieldset className="mb-4 min-w-0">
          <legend className="font-semibold">{w.objectives}</legend>
          {data && !parts.length && <p className="text-dust">{w.noObjectives}</p>}
          {parts.map((one) => (
            <label key={one.id} className="flex min-h-12 cursor-pointer items-start gap-3 py-2">
              <input
                type="checkbox"
                checked={objectives.includes(one.id)}
                onChange={(e) =>
                  setObjectives(
                    e.target.checked
                      ? [...objectives, one.id]
                      : objectives.filter((id) => id !== one.id),
                  )
                }
                className="mt-0.5 size-6 shrink-0 accent-brass"
              />
              <span>
                <span className="text-dust">{names.get(one.id)}: </span>
                {short(one.content)}
              </span>
            </label>
          ))}
        </fieldset>
        <Button type="submit" kind="quiet" label={w.saveUse} busy={form.busy} />
      </form>
    </Part>
  );
}

/** Says what happens to the text before anything is taken away. The safe choice has the focus. */
function Remove({
  places,
  back,
  close,
  ...shared
}: Shared & { places?: number; back: () => void; close: () => void }) {
  const { project, source, say } = shared;
  const store = useQueryClient();
  const remove = useMutation({
    networkMode: 'always',
    mutationFn: () => sourcesApi(project).remove(source.id),
    onSuccess: async () => {
      back();
      await store.invalidateQueries({ queryKey: libraryKey(project) });
      store.invalidateQueries({ queryKey: ['projects', project, 'claims'] });
      say(w.removed(source.details.title));
    },
  });
  return (
    <div role="alert" className="mt-4 max-w-2xl border-l-[3px] border-alert bg-panel p-4">
      <h3 className="font-semibold">{w.removeTitle}</h3>
      <p>
        {places === undefined ? w.removeUnknown : places ? w.removeCited(places) : w.removeUncited}
      </p>
      <p className="mb-3">{w.removeFinal}</p>
      {remove.error instanceof Refusal && <p className="mb-3 text-alert">{remove.error.inFull}</p>}
      <div className="flex flex-wrap gap-2">
        <Button kind="quiet" label={w.keep} autoFocus onClick={close} />
        <Button
          kind="danger"
          label={w.removeYes}
          busy={remove.isPending}
          onClick={() => remove.mutate()}
        />
      </div>
    </div>
  );
}
