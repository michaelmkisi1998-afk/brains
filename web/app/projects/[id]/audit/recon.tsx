'use client';

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useEffect, useRef, useState } from 'react';
import { Notice } from '@/components/area-head';
import { Button } from '@/components/button';
import { ForDocument, useAddress } from '@/components/documents';
import { Frame } from '@/components/frame';
import { aiKey, NeedsAi } from '@/components/needs-ai';
import { useSaid } from '@/components/said';
import { SeverityMark, Shape } from '@/components/severity';
import { Fault, Loading } from '@/components/states';
import { Refusal } from '@/lib/api';
import type { DocumentShown } from '@/lib/documents';
import { isLook } from '@/lib/look';
import {
  countOpen,
  type Issue,
  isChecking,
  isMoving,
  type Recon,
  reconKey,
  showRecon,
  startRecon,
} from '@/lib/recon';
import { play } from '@/lib/sound';
import { showTime, words } from '@/lib/words';
import { OneIssue, placeIn } from './issue';

const w = words.recon;

export function ReconPage({ project }: { project: string }) {
  return (
    <Frame>
      {() => (
        <ForDocument project={project} area="recon" help={w.help}>
          {(document) => <Desk key={document.id} project={project} document={document} />}
        </ForDocument>
      )}
    </Frame>
  );
}

function Desk({ project, document }: { project: string; document: DocumentShown }) {
  const looking = isLook(project);
  const store = useQueryClient();
  const key = reconKey(project, document.id);
  const { data, error, refetch } = useQuery({
    queryKey: key,
    queryFn: () => showRecon(project, document.id),
    refetchInterval: ({ state }) => (isMoving(state.data) ? 2000 : false),
  });
  const run = useMutation({
    mutationFn: () => startRecon(project, document.id),
    onSuccess: (now) => store.setQueryData(key, now),
    onError: () => store.invalidateQueries({ queryKey: aiKey }),
  });
  const busy = isChecking(data);
  const before = useRef(busy);
  useEffect(() => {
    if (before.current && !busy) {
      play(data?.audit?.status === 'succeeded' ? 'comms' : 'error');
      // The check also read the parts of the study.
      store.invalidateQueries({ queryKey: ['projects', project, 'research'] });
    }
    before.current = busy;
  }, [busy, data, store, project]);
  if (!data) return error ? <Fault error={error} again={refetch} /> : <Loading />;
  const { audit } = data;
  return (
    <>
      {!looking && !busy && (
        <div className="mb-4">
          <NeedsAi>
            <Button
              label={audit ? w.again : w.run}
              kind={audit && audit.status !== 'failed' && !audit.changed_since ? 'quiet' : 'main'}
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
      <Progress recon={data} looking={looking} />
      {audit && (data.issues.length > 0 || !busy) && (
        <Found project={project} document={document.id} recon={data} />
      )}
    </>
  );
}

/** How far the check is, how it ended, and whether it is still about the newest text. */
function Progress({ recon: { audit, issues }, looking }: { recon: Recon; looking: boolean }) {
  if (!audit) return <p>{looking ? w.noneThere : w.none}</p>;
  const about = (
    <p className="mb-4 text-small text-dust">{w.last(showTime(audit.created_at), audit.version)}</p>
  );
  if (audit.status === 'queued' || audit.status === 'running') {
    return (
      <Notice>
        <div role="status">
          <p className="font-semibold">{w.working}</p>
          <p>
            {audit.now
              ? w.step(Math.min(audit.done + 1, audit.steps), audit.steps, audit.now)
              : w.queued}
          </p>
        </div>
        <div aria-hidden="true" className="my-3 flex max-w-xl gap-1">
          {Array.from({ length: audit.steps }, (_, n) => (
            <span
              // biome-ignore lint/suspicious/noArrayIndexKey: steps are only counted.
              key={n}
              className={`h-2 flex-1 ${n < audit.done ? 'bg-brass' : n === audit.done && audit.now ? 'border border-brass' : 'bg-raised'}`}
            />
          ))}
        </div>
        <p className="text-dust">
          {looking ? w.soFar : `${w.leave} ${issues.length ? '' : w.soFar}`}
        </p>
      </Notice>
    );
  }
  const clear = audit.status === 'succeeded' && !issues.length;
  return (
    <div>
      <div role="status">
        {audit.status === 'failed' && (
          <Notice tone="alert">
            <p className="font-semibold text-alert">
              <span aria-hidden="true">▲ </span>
              {w.failed}
            </p>
            <p>{audit.error}</p>
          </Notice>
        )}
        {clear && (
          <Notice tone="clear">
            <h2>{w.clear}</h2>
            <p>{w.clearBody}</p>
          </Notice>
        )}
        {audit.status === 'succeeded' && !clear && (
          <p className="mb-2">
            <span className="font-semibold">{w.done}</span> {w.doneLine(issues.length)}
          </p>
        )}
        {audit.changed_since && !looking && <Notice>{w.changed(audit.version)}</Notice>}
      </div>
      {about}
    </div>
  );
}

type Shown = keyof typeof w.filters;

/** The list and the one that is open: side by side, or one after the other on a small screen. */
function Found({ project, document, recon }: { project: string; document: string; recon: Recon }) {
  const { issues, audit } = recon;
  const { get, go } = useAddress();
  const { say, shown } = useSaid();
  const named = issues.find((one) => one.id === get('issue'));
  const [filter, setFilter] = useState<Shown>(named?.status ?? 'open');
  const list = useRef<HTMLDivElement>(null);
  const detail = useRef<HTMLHeadingElement>(null);
  const back = useRef('');
  const lines = issues.filter((one) => one.status === filter);
  const open = named ?? lines[0];
  const chosen = named?.id;
  // On a small screen the list gives way, so the focus goes along, there and back.
  useEffect(() => {
    if (list.current?.offsetParent === null) {
      detail.current?.focus();
      back.current = chosen ?? '';
    } else if (back.current && !chosen) {
      list.current?.querySelector<HTMLElement>(`[data-issue="${back.current}"]`)?.focus();
      back.current = '';
    }
  }, [chosen]);
  if (!issues.length) return null;
  return (
    <section aria-labelledby="found">
      <h2 id="found" className={named ? 'max-lg:sr-only' : ''}>
        {w.found}
        <span className="block font-sans text-small font-normal text-dust normal-case">
          {w.foundLine}
        </span>
      </h2>
      {shown}
      <div className="mt-4 grid items-start gap-6 lg:grid-cols-[minmax(0,5fr)_minmax(0,7fr)]">
        <div ref={list} className={named ? 'max-lg:hidden' : ''}>
          <ul aria-label={w.counts} className="mb-4 flex flex-wrap gap-x-5 gap-y-1">
            {countOpen(issues).map(([severity, n]) => (
              <li key={severity} className={n ? '' : 'text-dust'}>
                <SeverityMark of={severity} /> <strong>{n}</strong>
              </li>
            ))}
          </ul>
          <fieldset className="mb-3">
            <legend className="sr-only">{w.show}</legend>
            <div className="flex flex-wrap gap-2">
              {(['open', 'resolved'] as const).map((one) => (
                <label
                  key={one}
                  className="flex min-h-12 cursor-pointer items-center gap-2 border border-line px-3 hover:bg-raised has-checked:border-brass has-checked:bg-raised has-focus-visible:outline-3 has-focus-visible:outline-offset-2 has-focus-visible:outline-brass"
                >
                  <input
                    type="radio"
                    name="shown"
                    className="size-4 shrink-0 accent-brass"
                    checked={filter === one}
                    onChange={() => {
                      setFilter(one);
                      if (named) go({ issue: undefined });
                    }}
                  />
                  {w.filters[one]} {issues.filter((issue) => issue.status === one).length}
                </label>
              ))}
            </div>
          </fieldset>
          {!lines.length && <p>{filter === 'open' ? w.noOpen : w.noResolved}</p>}
          <ul className={lines.length ? 'border-t border-raised' : ''}>
            {lines.map((one) => (
              <IssueLine
                key={one.id}
                issue={one}
                current={open?.id === one.id}
                choose={() => go({ document, issue: one.id })}
              />
            ))}
          </ul>
        </div>
        {open && (
          <OneIssue
            key={open.id}
            project={project}
            document={document}
            issue={open}
            checking={audit?.status === 'queued' || audit?.status === 'running'}
            title={detail}
            chosen={!!named}
            back={() => go({ issue: undefined })}
            say={say}
          />
        )}
      </div>
    </section>
  );
}

function IssueLine({
  issue,
  current,
  choose,
}: {
  issue: Issue;
  current: boolean;
  choose: () => void;
}) {
  return (
    <li className="border-b border-raised">
      <button
        type="button"
        data-issue={issue.id}
        aria-current={current ? 'true' : undefined}
        onClick={choose}
        className="flex min-h-12 w-full cursor-pointer gap-3 border-l-[3px] border-transparent px-3 py-2 text-left hover:bg-panel lg:aria-[current]:border-brass lg:aria-[current]:bg-raised"
      >
        <span className="shrink-0">
          <Shape of={issue.severity} />
          <span className="sr-only">{w.severity[issue.severity]}: </span>
        </span>
        <span className="min-w-0">
          <span className="block font-semibold">{issue.title}</span>
          <span className="block text-small text-dust">{placeIn(issue)}</span>
        </span>
      </button>
    </li>
  );
}
