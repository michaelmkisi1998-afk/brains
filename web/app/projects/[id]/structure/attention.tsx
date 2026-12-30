'use client';

import { useMutation, useQueryClient } from '@tanstack/react-query';
import Link from 'next/link';
import { Button, Titled } from '@/components/button';
import type { Say } from '@/components/said';
import { Refusal } from '@/lib/api';
import { editorPath } from '@/lib/documents';
import { isLook } from '@/lib/look';
import {
  type Dated,
  gapsOf,
  inOrder,
  namesOf,
  type Study,
  studyApi,
  studyKey,
} from '@/lib/research';
import { words } from '@/lib/words';

const w = words.research;

/** What is missing between the parts, in plain words. */
export function Gaps({ study }: { study: Study }) {
  const names = namesOf(inOrder(study.components));
  const about = [...gapsOf(study, null), ...study.gaps.filter((gap) => gap.component_id)];
  return (
    <section aria-labelledby="gaps" className="mb-8">
      <h2 id="gaps">
        <Titled of={w.gaps.title} />
      </h2>
      {!about.length && (
        <p>
          <span aria-hidden="true" className="text-clear">
            ✓{' '}
          </span>
          {w.gaps.none}
        </p>
      )}
      <ul className="mt-1">
        {about.map((gap) => (
          <li key={`${gap.component_id}${gap.kind}`} className="py-1">
            <span aria-hidden="true" className="text-alert">
              ○{' '}
            </span>
            {gap.component_id && (
              <span className="font-semibold">{names.get(gap.component_id)}: </span>
            )}
            {w.gaps.kinds[gap.kind]}
          </li>
        ))}
      </ul>
    </section>
  );
}

/** What stands on something that has changed. The researcher looks at each and decides. */
export function OutOfDate({ project, study, say }: { project: string; study: Study; say: Say }) {
  const store = useQueryClient();
  const looked = useMutation({
    mutationFn: (mark: Dated) => studyApi(project).looked(mark),
    onSuccess: (now, mark) => {
      store.setQueryData(studyKey(project), now);
      say(w.dated.done(mark.name));
    },
    onError: async (problem) => {
      await store.invalidateQueries({ queryKey: studyKey(project) });
      say(problem instanceof Refusal ? problem.inFull : problem.message, { bad: true });
    },
  });
  if (!study.out_of_date.length) return null;
  return (
    <section aria-labelledby="dated" className="mb-8">
      <h2 id="dated">
        <Titled of={w.dated.title} />
      </h2>
      <ul className="mt-2 border-t border-raised">
        {study.out_of_date.map((mark) => {
          return (
            <li
              key={`${mark.target_id}${mark.cause_id}`}
              className="flex flex-wrap items-center justify-between gap-x-6 gap-y-2 border-b border-raised py-3"
            >
              <p className="min-w-0 flex-1 basis-60">
                <span aria-hidden="true" className="text-brass">
                  ↻{' '}
                </span>
                <span className="font-semibold">
                  {mark.document_id ? (
                    <Link href={`${editorPath(project, mark.document_id)}#${mark.target_id}`}>
                      {mark.name}
                    </Link>
                  ) : (
                    mark.name
                  )}
                </span>
                <span className="block">{w.dated.because(mark.cause_name)}</span>
              </p>
              {!isLook(project) && (
                <Button
                  kind="quiet"
                  label={w.dated.fine}
                  aria-label={w.dated.fineFor(mark.name)}
                  busy={looked.isPending && looked.variables === mark}
                  onClick={() => looked.mutate(mark)}
                />
              )}
            </li>
          );
        })}
      </ul>
    </section>
  );
}
