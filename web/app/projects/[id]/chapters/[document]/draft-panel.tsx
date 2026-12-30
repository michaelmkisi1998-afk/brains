'use client';

import { useQuery } from '@tanstack/react-query';
import { useEffect, useRef, useState } from 'react';
import { Button } from '@/components/button';
import { Area, Choice, type Errors, Problems, useSend } from '@/components/form';
import { NeedsAi } from '@/components/needs-ai';
import { usePrepare } from '@/components/solutions';
import { Fault, Loading } from '@/components/states';
import { api, ask } from '@/lib/api';
import type { components } from '@/lib/api-types';
import { inOrder, namesOf, studyApi, studyKey } from '@/lib/research';
import { words } from '@/lib/words';

const w = words.draft;
type S = components['schemas'];
type Part = S['DraftPartShown'];
type Asked = S['AskedFor'];

/** Asks for a first draft of this section. It arrives as a solution, and changes nothing by itself. */
export function DraftPanel(shared: {
  project: string;
  document: string;
  section: string;
  heading: string;
  /** False if the section is still empty. */
  written: boolean;
  /** Sends what is typed, so that BRAINS reads the newest text. False if it could not. */
  secure: () => Promise<boolean>;
  say: (text: string) => void;
  close: () => void;
}) {
  const { project, heading } = shared;
  const title = useRef<HTMLHeadingElement>(null);
  useEffect(() => title.current?.focus(), []);
  const { data, error, refetch } = useQuery({
    queryKey: ['projects', project, 'drafts'],
    queryFn: () =>
      ask(
        api.GET('/api/v1/projects/{project_id}/drafts', {
          params: { path: { project_id: project } },
        }),
      ),
    staleTime: 0,
  });
  return (
    <section
      aria-labelledby="draft-title"
      className="mb-4 border-t-[3px] border-brass bg-panel p-4 text-bone sm:p-6"
    >
      <h2 id="draft-title" ref={title} tabIndex={-1} className="outline-none">
        {w.title(heading || words.paper.noHeading)}
      </h2>
      <p className="my-3 max-w-prose">{w.help}</p>
      <NeedsAi>
        {data ? (
          <Form {...shared} parts={data} />
        ) : error ? (
          <Fault error={error} again={refetch} />
        ) : (
          <Loading />
        )}
      </NeedsAi>
    </section>
  );
}

function Form({
  project,
  document,
  section,
  written,
  parts,
  secure,
  say,
  close,
}: Parameters<typeof DraftPanel>[0] & { parts: Part[] }) {
  const [part, setPart] = useState<Asked['part'] | ''>('');
  const [objective, setObjective] = useState('');
  const [note, setNote] = useState('');
  const [keep, setKeep] = useState(false);
  const review = part === 'empirical_review';
  const study = useQuery({
    queryKey: studyKey(project),
    queryFn: studyApi(project).show,
    enabled: review,
  });
  const components = inOrder(study.data?.components ?? []);
  const names = namesOf(components);
  const objectives = Object.fromEntries(
    components
      .filter(
        (one) =>
          one.kind === 'objective' &&
          one.status === 'confirmed' &&
          one.details?.scope !== 'general',
      )
      .map((one) => [one.id, `${names.get(one.id)}: ${one.content}`]),
  );
  const prepare = usePrepare(project, document, () =>
    ask(
      api.POST(
        '/api/v1/projects/{project_id}/documents/{document_id}/sections/{section_id}/draft',
        {
          params: { path: { project_id: project, document_id: document, section_id: section } },
          body: {
            part: part as Asked['part'],
            objective_id: review ? objective : null,
            note: note.trim(),
            keep: written && keep,
          },
        },
      ),
    ),
  );
  const form = useSend(
    (): Errors => ({
      ...(part ? {} : { 'draft-part': w.choose }),
      ...(review && !objective ? { 'draft-objective': w.chooseObjective } : {}),
    }),
    async () => {
      if (await secure()) prepare.start();
      else say(words.versions.unsent);
    },
  );
  const ready = parts.filter((one) => one.ready);
  const waiting = parts.filter((one) => !one.ready);
  return (
    <form noValidate onSubmit={form.submit} aria-labelledby="draft-title" className="max-w-2xl">
      <Problems form={form} />
      {ready.length ? (
        <>
          <Choice
            id="draft-part"
            label={<span className="font-semibold">{w.part}</span>}
            empty={words.plan.choose}
            options={Object.fromEntries(ready.map((one) => [one.key, one.name]))}
            value={part}
            onChange={(e) => setPart(e.target.value as Asked['part'])}
          />
          {review && (
            <Choice
              id="draft-objective"
              label={<span className="font-semibold">{w.objective}</span>}
              empty={words.plan.choose}
              options={objectives}
              value={objective}
              onChange={(e) => setObjective(e.target.value)}
            />
          )}
          <Area
            id="draft-note"
            label={`${w.note} (${words.optional})`}
            hint={w.noteHint}
            maxLength={2000}
            value={note}
            onChange={(e) => setNote(e.target.value)}
          />
          {written && (
            <div className="mb-4">
              <label className="flex min-h-12 cursor-pointer items-center gap-3">
                <input
                  type="checkbox"
                  checked={keep}
                  onChange={(e) => setKeep(e.target.checked)}
                  className="size-5 shrink-0 accent-brass"
                />
                {w.keep}
              </label>
              {!keep && <p className="text-small text-dust">{w.replaces}</p>}
            </div>
          )}
        </>
      ) : (
        <p className="mb-2">{w.none}</p>
      )}
      {waiting.length > 0 && (
        <details open={!ready.length} className="mb-4">
          <summary className="flex min-h-12 w-fit cursor-pointer items-center text-intel underline">
            {w.needs}
          </summary>
          <ul className="list-disc pl-6">
            {waiting.map((one) => (
              <li key={one.key}>{w.needsLine(one.name, one.needs.join(', '))}</li>
            ))}
          </ul>
        </details>
      )}
      {prepare.problem}
      <div className="mt-3 flex flex-wrap gap-2">
        {ready.length > 0 && (
          <Button type="submit" label={w.start} busy={form.busy || prepare.busy} />
        )}
        <Button kind="quiet" label={w.cancel} onClick={close} />
      </div>
    </form>
  );
}
