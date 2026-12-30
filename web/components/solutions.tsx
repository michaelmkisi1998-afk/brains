'use client';

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import Link from 'next/link';
import { useRouter } from 'next/navigation';
import { useCallback } from 'react';
import { Refusal } from '@/lib/api';
import {
  type About,
  everySolution,
  type Solution,
  solutionKey,
  solutionPath,
  stateOf,
} from '@/lib/solutions';
import { showTime, words } from '@/lib/words';
import { aiKey } from './needs-ai';

const w = words.solution;

/** Asks for a solution and goes to it. The page there tells how far it is. */
export function usePrepare(
  project: string,
  document: string | undefined,
  ask: () => Promise<Solution>,
) {
  const router = useRouter();
  const store = useQueryClient();
  const { mutate, isPending, error } = useMutation({
    mutationFn: ask,
    onSuccess: (made) => {
      store.setQueryData(solutionKey(project, made.id), made);
      router.push(solutionPath(project, made.id, document));
    },
    onError: () => store.invalidateQueries({ queryKey: aiKey }),
  });
  return {
    start: useCallback(() => mutate(), [mutate]),
    busy: isPending,
    problem: error instanceof Refusal && (
      <p role="alert" className="mt-3 text-alert">
        {error.inFull}
      </p>
    ),
  };
}

/** The solutions that were prepared before, each with what became of it. */
export function Prepared({
  project,
  document,
  about,
  title,
  fresh,
}: {
  project: string;
  document?: string;
  about: About;
  title: string;
  /** The list is asked for again when this changes. */
  fresh?: string;
}) {
  const { data } = useQuery({
    queryKey: ['projects', project, 'solutions', about, fresh],
    queryFn: () => everySolution(project, about),
  });
  const lines = data?.filter((one) => one.kind !== 'undo');
  if (!lines?.length) return null;
  return (
    <section className="mt-6">
      <h4 className="font-semibold">{title}</h4>
      <ul>
        {lines.map((one) => (
          <li key={one.id} className="border-b border-raised">
            <Link
              href={solutionPath(project, one.id, document)}
              className="flex min-h-12 flex-col justify-center py-2"
            >
              {one.solution ?? w.title}
              <span className="text-small text-dust">
                {w.status[stateOf(one)]} · {showTime(one.created_at)}
              </span>
            </Link>
          </li>
        ))}
      </ul>
    </section>
  );
}
