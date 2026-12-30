'use client';

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import Link from 'next/link';
import { useState } from 'react';
import { Button } from '@/components/button';
import { type Place, placeName } from '@/components/documents';
import { NeedsAi } from '@/components/needs-ai';
import type { Say } from '@/components/said';
import { Prepared, usePrepare } from '@/components/solutions';
import { Fault, Loading } from '@/components/states';
import { Refusal } from '@/lib/api';
import { editorPath } from '@/lib/documents';
import { isLook } from '@/lib/look';
import { type Comment, ordersApi, ordersKey } from '@/lib/orders';
import { solveComment } from '@/lib/solutions';
import { showDate, words } from '@/lib/words';
import { EditComment } from './edit-comment';

const w = words.orders;

/** One comment: what was said, the answer, and what was changed for it. */
export function OneComment({
  project,
  comment,
  places,
  many,
  document,
  say,
}: {
  project: string;
  comment: Comment;
  places: Place[];
  many: boolean;
  /** The one that an answer is worked out in, if the comment names no section. */
  document?: string;
  say: Say;
}) {
  const looking = isLook(project);
  const store = useQueryClient();
  const [editing, setEditing] = useState<'edit' | 'resolve'>();
  const open = comment.status === 'open';
  const place = places.find((one) => one.id === comment.section_id);
  const inside = place?.document.id ?? document;
  const refresh = () => store.invalidateQueries({ queryKey: ordersKey(project) });
  const settle = useMutation({
    mutationFn: () => ordersApi(project).settle(comment.id, open),
    onSuccess: async () => {
      await refresh();
      say((open ? w.resolved : w.reopened)(comment.number));
    },
    onError: async (problem) => {
      await refresh();
      say(problem instanceof Refusal ? problem.inFull : problem.message, { bad: true });
    },
  });
  const prepare = usePrepare(project, inside, () =>
    solveComment(project, inside ?? '', comment.id),
  );
  const name = `comment-${comment.number}`;
  const hears = (label: string) => `${label}: ${w.number(comment.number)}`;
  return (
    <li
      className={`mb-4 border-l-[3px] bg-panel p-4 sm:p-6 ${open ? 'border-brass' : 'border-clear'}`}
    >
      <article aria-labelledby={name}>
        <h3 id={name} className="font-label text-label font-semibold">
          {w.number(comment.number)}
          <span className="font-sans text-body font-normal">
            {' '}
            <span aria-hidden="true" className={open ? 'text-brass' : 'text-clear'}>
              {open ? '○' : '✓'}
            </span>{' '}
            {w.status[comment.status]}
          </span>
        </h3>
        <p className="text-small text-dust">
          {comment.section_id && (
            <>
              {w.about}{' '}
              {place ? (
                <Link href={`${editorPath(project, place.document.id)}#${place.id}`}>
                  {placeName(place, many)}
                </Link>
              ) : (
                (comment.section_name ?? w.gone)
              )}
            </>
          )}
          {comment.section_id && comment.received_on && ' · '}
          {comment.received_on && w.received(showDate(comment.received_on))}
        </p>
        <blockquote className="my-3 max-w-prose whitespace-pre-line">{comment.comment}</blockquote>
        {comment.like_number !== null && open && (
          <p className="mb-3 max-w-prose border-l-[3px] border-brass bg-raised p-3">
            {(looking ? w.likeThere : w.like)(comment.like_number)}
          </p>
        )}
        <p className="max-w-prose whitespace-pre-line">
          <span className="font-semibold">{looking ? w.replyThere : w.reply}: </span>
          {comment.reply || <span className="text-dust">{w.noReply}</span>}
        </p>
        <WhatChanged project={project} comment={comment} />
        {editing ? (
          <EditComment
            project={project}
            comment={comment}
            places={places}
            many={many}
            resolve={editing === 'resolve'}
            done={(text) => {
              setEditing(undefined);
              say(text);
            }}
            close={() => setEditing(undefined)}
          />
        ) : (
          !looking && (
            <div className="mt-4 flex flex-wrap items-start gap-2">
              {open && inside && (
                <NeedsAi>
                  <Button
                    kind="quiet"
                    label={w.prepare}
                    aria-label={hears(w.prepare.join(', '))}
                    busy={prepare.busy}
                    onClick={prepare.start}
                  />
                </NeedsAi>
              )}
              <Button
                kind="quiet"
                label={w.edit}
                aria-label={hears(w.edit)}
                onClick={() => setEditing('edit')}
              />
              <Button
                kind="quiet"
                label={open ? w.resolve : w.reopen}
                aria-label={hears(open ? w.resolve : w.reopen)}
                busy={settle.isPending}
                onClick={() => (open && !comment.reply ? setEditing('resolve') : settle.mutate())}
              />
            </div>
          )
        )}
        {prepare.problem}
        <Prepared
          project={project}
          document={inside}
          about={{ feedback_item_id: comment.id }}
          title={w.earlier}
        />
      </article>
    </li>
  );
}

/** Asked for only when somebody opens it. */
function WhatChanged({ project, comment }: { project: string; comment: Comment }) {
  const [open, setOpen] = useState(false);
  const { data, error, refetch } = useQuery({
    queryKey: [...ordersKey(project), comment.id],
    queryFn: () => ordersApi(project).show(comment.id),
    enabled: open,
    staleTime: 0,
  });
  return (
    <details className="mt-2" onToggle={(e) => setOpen(e.currentTarget.open)}>
      <summary className="min-h-12 cursor-pointer py-3 font-semibold">{w.changed}</summary>
      {error ? <Fault error={error} again={refetch} /> : !data && <Loading />}
      {data?.changes.length === 0 && <p>{w.unchanged}</p>}
      {data?.changes.map((one) => (
        <section key={one.section_id} aria-label={one.section_name} className="mb-4">
          <h4 className="mb-2 font-semibold">{one.section_name}</h4>
          <div className="grid gap-4 md:grid-cols-2">
            {(['before', 'after'] as const).map((side) => (
              <div key={side} className="min-w-0">
                <p className="mb-1">{w[side]}</p>
                <div className="paper">
                  {one[side].length ? (
                    // biome-ignore lint/suspicious/noArrayIndexKey: paragraphs have no names, and this list is only read.
                    one[side].map((text, n) => <p key={n}>{text}</p>)
                  ) : (
                    <p className="note">{w.nothing}</p>
                  )}
                </div>
              </div>
            ))}
          </div>
        </section>
      ))}
    </details>
  );
}
