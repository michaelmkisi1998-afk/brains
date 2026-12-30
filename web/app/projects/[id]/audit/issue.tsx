'use client';

import { useMutation, useQueryClient } from '@tanstack/react-query';
import Link from 'next/link';
import type { RefObject } from 'react';
import { Button } from '@/components/button';
import { NeedsAi } from '@/components/needs-ai';
import type { Say } from '@/components/said';
import { SeverityMark } from '@/components/severity';
import { Prepared, usePrepare } from '@/components/solutions';
import { Refusal } from '@/lib/api';
import { editorPath } from '@/lib/documents';
import { isLook } from '@/lib/look';
import { type Issue, reconKey, settleIssue } from '@/lib/recon';
import { solveIssue } from '@/lib/solutions';
import { showDate, words } from '@/lib/words';

const w = words.recon;

/** "Chapter Three, page 18, paragraph 2". */
export function placeIn({ section_id, section_name, page, paragraph }: Issue): string {
  if (!section_id) return w.missing;
  if (!section_name) return w.removed;
  return [section_name, page && w.page(page), paragraph && w.paragraph(paragraph)]
    .filter(Boolean)
    .join(', ');
}

/** Everything about one weak point, and what can be done about it. */
export function OneIssue({
  project,
  document,
  issue,
  checking,
  title,
  chosen,
  back,
  say,
}: {
  project: string;
  document: string;
  issue: Issue;
  checking: boolean;
  title: RefObject<HTMLHeadingElement | null>;
  /** False if it is only shown because it is the first one, which a small screen does not do. */
  chosen: boolean;
  back: () => void;
  say: Say;
}) {
  const looking = isLook(project);
  const store = useQueryClient();
  const open = issue.status === 'open';
  const settle = useMutation({
    mutationFn: () => settleIssue(project, issue.id, open),
    onSuccess: async () => {
      await store.invalidateQueries({ queryKey: reconKey(project, document) });
      say(open ? w.resolved : w.reopened);
    },
    onError: (problem) =>
      say(problem instanceof Refusal ? problem.inFull : problem.message, { bad: true }),
  });
  const prepare = usePrepare(project, document, () => solveIssue(project, issue.id));
  const facts = [
    [w.wrong, issue.explanation],
    [w.why, issue.why_it_matters],
    [w.advice, issue.recommendation],
  ] as const;
  return (
    <article
      aria-labelledby="weak-point"
      className={`bg-panel p-4 sm:p-6 ${chosen ? '' : 'max-lg:hidden'}`}
    >
      <button
        type="button"
        onClick={back}
        className="mb-2 min-h-12 cursor-pointer text-intel underline lg:hidden"
      >
        <span aria-hidden="true">‹ </span>
        {w.back}
      </button>
      <p className="mb-1 flex flex-wrap gap-x-4">
        <SeverityMark of={issue.severity} />
        <span className="font-semibold">{w.certainty[issue.certainty]}</span>
      </p>
      <h3
        id="weak-point"
        ref={title}
        tabIndex={-1}
        className="font-label text-heading font-semibold outline-none"
      >
        {issue.title}
      </h3>
      <p className="mt-1">
        {placeIn(issue)}
        {issue.section_id && issue.section_name && (
          <>
            {' · '}
            <Link
              href={`${editorPath(project, document)}#${issue.section_id}`}
              className="inline-flex min-h-6 items-center"
            >
              {w.open}
            </Link>
          </>
        )}
      </p>
      <p className="mt-1 text-small text-dust">{w.certaintyMeans[issue.certainty]}</p>
      <dl className="mt-4 max-w-prose">
        {facts.map(([name, text]) => (
          <div key={name} className="mb-3">
            <dt className="font-semibold">{name}</dt>
            <dd>{text}</dd>
          </div>
        ))}
      </dl>
      <Second issue={issue} looking={looking} />
      {!open && issue.resolved_at && (
        <p className="mb-4 text-dust">
          <span aria-hidden="true" className="text-clear">
            ✓{' '}
          </span>
          {(looking ? w.resolvedOnThere : w.resolvedOn)(showDate(issue.resolved_at))}
        </p>
      )}
      {!looking && (
        <div className="flex flex-wrap items-start gap-3">
          {open && !checking && (
            <NeedsAi>
              <Button label={w.solution} busy={prepare.busy} onClick={prepare.start} />
            </NeedsAi>
          )}
          <Button
            kind="quiet"
            label={open ? w.resolve : w.reopen}
            busy={settle.isPending}
            onClick={() => settle.mutate()}
          />
        </div>
      )}
      {prepare.problem}
      <Prepared
        project={project}
        document={document}
        about={{ issue_id: issue.id }}
        title={w.earlier}
        fresh={issue.recheck?.status}
      />
    </article>
  );
}

/** What BRAINS saw when it looked again at the changed text. The researcher still decides. */
function Second({ issue: { recheck, status }, looking }: { issue: Issue; looking: boolean }) {
  if (!recheck) return null;
  const gone = recheck.status === 'done' && recheck.gone;
  const says =
    recheck.status === 'done'
      ? w.recheck[gone ? 'gone' : 'still']
      : w.recheck[recheck.status === 'failed' ? 'failed' : 'checking'];
  return (
    <div
      role="status"
      className={`mb-4 max-w-prose border-l-[3px] bg-raised p-3 ${gone ? 'border-clear' : 'border-brass'}`}
    >
      <p className="text-small text-dust">{w.second}</p>
      <p className="font-semibold">
        <span aria-hidden="true" className={gone ? 'text-clear' : 'text-brass'}>
          {gone ? '✓' : recheck.status === 'checking' ? '▸' : '▲'}{' '}
        </span>
        {says}
      </p>
      {recheck.why && <p>{recheck.why}</p>}
      {recheck.status === 'done' && status === 'open' && !looking && (
        <p className="text-dust">{w.decide}</p>
      )}
    </div>
  );
}
