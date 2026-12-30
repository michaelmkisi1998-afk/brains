'use client';

import { useMutation, useQueryClient } from '@tanstack/react-query';
import Link from 'next/link';
import { useState } from 'react';
import { Button } from '@/components/button';
import { type Place, placeName } from '@/components/documents';
import { Choice, type Errors, Problems, useSend } from '@/components/form';
import type { Say } from '@/components/said';
import { Refusal } from '@/lib/api';
import { editorPath } from '@/lib/documents';
import { isLook } from '@/lib/look';
import { type Part, type Relation, type Study, studyApi, studyKey } from '@/lib/research';
import { words } from '@/lib/words';
import { linksOf, Signs } from './map';
import { detailLines, PartForm } from './part-form';

const w = words.research;

export type Shared = {
  project: string;
  study: Study;
  names: Map<string, string>;
  places: Place[];
  many: boolean;
  say: Say;
};

/** One part of the study, with everything that can be done to it. */
export function OnePart({ part, ...shared }: Shared & { part: Part }) {
  const { project, study, names, places, many, say } = shared;
  const looking = isLook(project);
  const store = useQueryClient();
  const calls = studyApi(project);
  const [doing, setDoing] = useState<'edit' | 'remove' | 'link'>();
  const name = names.get(part.id) ?? '';
  const act = useMutation({
    mutationFn: ({ work }: { work: () => Promise<unknown>; says: string }) => work(),
    onSuccess: async (_, { says }) => {
      await store.invalidateQueries({ queryKey: studyKey(project) });
      say(says);
    },
    onError: (problem) =>
      say(problem instanceof Refusal ? problem.inFull : problem.message, { bad: true }),
  });
  const place = places.find((one) => one.id === part.source_section_id);
  const links = linksOf(study, part, names);
  const guessed = part.status === 'suggested';
  const hears = (label: string) => `${label}: ${name}`;
  if (doing === 'edit') {
    return (
      <li>
        <PartForm part={part} {...shared} close={() => setDoing(undefined)} />
      </li>
    );
  }
  return (
    <li
      className={`mb-4 border-l-[3px] bg-panel p-4 ${guessed ? 'border-dashed border-intel' : 'border-line'}`}
    >
      <article aria-label={name}>
        <h3 className="font-label text-label font-semibold">{name}</h3>
        <p className="max-w-prose whitespace-pre-line">{part.content}</p>
        {detailLines(part).map(([label, value]) => (
          <p key={label} className="text-small">
            <span className="text-dust">{label}: </span>
            {value}
          </p>
        ))}
        <Signs study={study} part={part} names={names} />
        {(place || part.source_excerpt) && (
          <p className="mt-1 max-w-prose text-small text-dust">
            {part.source_excerpt && <>“{part.source_excerpt}” </>}
            {place && (
              <>
                {w.plan.from}{' '}
                <Link href={`${editorPath(project, place.document.id)}#${place.id}`}>
                  {placeName(place, many)}
                </Link>
                {part.source_page && `, ${w.plan.page(part.source_page)}`}
              </>
            )}
          </p>
        )}
        {links.length > 0 && (
          <ul aria-label={w.plan.links} className="mt-2">
            {links.map(({ link, text, guessed: unsure }) => (
              <li
                key={`${link.to_id}${link.relation}`}
                className="flex flex-wrap items-center gap-x-4"
              >
                {text}
                {!looking && unsure && (
                  <button
                    type="button"
                    className="min-h-12 cursor-pointer text-intel underline"
                    aria-label={w.plan.linkRight(names.get(link.to_id) ?? '')}
                    onClick={() =>
                      act.mutate({
                        work: () =>
                          calls.join({
                            from_id: link.from_id,
                            to_id: link.to_id,
                            relation: link.relation,
                          }),
                        says: w.plan.linkChecked,
                      })
                    }
                  >
                    {w.plan.linkRightShort}
                  </button>
                )}
                {!looking && link.id && (
                  <button
                    type="button"
                    className="min-h-12 cursor-pointer text-intel underline"
                    aria-label={w.plan.linkRemove(names.get(link.to_id) ?? '')}
                    onClick={() =>
                      act.mutate({
                        work: () => calls.partWays(link.id ?? ''),
                        says: w.plan.unlinked,
                      })
                    }
                  >
                    {w.plan.remove}
                  </button>
                )}
              </li>
            ))}
          </ul>
        )}
        {!looking && !doing && (
          <div className="mt-3 flex flex-wrap gap-2">
            {guessed && (
              <Button
                kind="quiet"
                label={w.plan.confirm}
                aria-label={hears(w.plan.confirm)}
                busy={act.isPending}
                onClick={() =>
                  act.mutate({ work: () => calls.confirm(part.id), says: w.plan.checked(name) })
                }
              />
            )}
            <Button
              kind="quiet"
              label={guessed ? w.plan.correct : w.plan.edit}
              aria-label={hears(guessed ? w.plan.correct : w.plan.edit)}
              onClick={() => setDoing('edit')}
            />
            {study.components.length > 1 && (
              <Button
                kind="quiet"
                label={w.plan.linkTo}
                aria-label={hears(w.plan.linkTo)}
                onClick={() => setDoing('link')}
              />
            )}
            <Button
              kind="quiet"
              label={w.plan.remove}
              aria-label={hears(w.plan.remove)}
              onClick={() => setDoing('remove')}
            />
          </div>
        )}
        {doing === 'remove' && (
          <div role="alert" className="mt-3">
            <p className="mb-2">{w.plan.removeAsk}</p>
            <div className="flex flex-wrap gap-2">
              <Button
                kind="quiet"
                label={w.plan.keep}
                autoFocus
                onClick={() => setDoing(undefined)}
              />
              <Button
                kind="danger"
                label={w.plan.removeYes}
                busy={act.isPending}
                onClick={() =>
                  act.mutate({ work: () => calls.remove(part.id), says: w.plan.removed(name) })
                }
              />
            </div>
          </div>
        )}
        {doing === 'link' && <LinkForm part={part} {...shared} close={() => setDoing(undefined)} />}
      </article>
    </li>
  );
}

const USUAL: Partial<Record<Part['kind'], Relation>> = {
  question: 'answers',
  hypothesis: 'tests',
  variable: 'measures',
  finding: 'answers',
  conclusion: 'concludes',
  recommendation: 'addresses',
};

function LinkForm({
  part,
  project,
  study,
  names,
  say,
  close,
}: Shared & { part: Part; close: () => void }) {
  const [to, setTo] = useState('');
  const [relation, setRelation] = useState<Relation>(USUAL[part.kind] ?? 'supports');
  const store = useQueryClient();
  const id = `link-${part.id}`;
  const form = useSend(
    (): Errors => (to ? {} : { [id]: w.plan.noOther }),
    async () => {
      const body = { from_id: part.id, to_id: to, relation };
      store.setQueryData(studyKey(project), await studyApi(project).join(body));
      close();
      say(w.plan.linked);
    },
  );
  const others = Object.fromEntries(
    study.components
      .filter((one) => one.id !== part.id)
      .map((one) => [one.id, names.get(one.id) ?? '']),
  );
  return (
    <form noValidate onSubmit={form.submit} className="mt-3 max-w-xl">
      <Problems form={form} />
      <Choice
        id={`${id}-how`}
        label={<span className="font-semibold">{w.plan.linkHow}</span>}
        options={w.relations}
        value={relation}
        onChange={(e) => setRelation(e.target.value as Relation)}
      />
      <Choice
        id={id}
        label={<span className="font-semibold">{w.plan.linkOther}</span>}
        empty={w.plan.choose}
        options={others}
        value={to}
        onChange={(e) => setTo(e.target.value)}
      />
      <div className="flex flex-wrap gap-2">
        <Button type="submit" kind="quiet" label={w.plan.linkSave} busy={form.busy} />
        <Button kind="quiet" label={w.plan.cancel} onClick={close} />
      </div>
    </form>
  );
}
