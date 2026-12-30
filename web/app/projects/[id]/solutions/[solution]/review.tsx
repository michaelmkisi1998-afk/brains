'use client';

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import Link from 'next/link';
import { useEffect, useRef, useState } from 'react';
import { Notice } from '@/components/area-head';
import { Button, linkLook, Titled } from '@/components/button';
import { Frame } from '@/components/frame';
import { NeedsAi } from '@/components/needs-ai';
import { SeverityMark } from '@/components/severity';
import { usePrepare } from '@/components/solutions';
import { Fault, isMissing, Loading, Missing } from '@/components/states';
import { Refusal } from '@/lib/api';
import { areaPath } from '@/lib/areas';
import { editorPath } from '@/lib/documents';
import { isLook } from '@/lib/look';
import { issuePath, reconKey, showRecon } from '@/lib/recon';
import {
  type Change,
  type Solution,
  solutionApi,
  solutionKey,
  solveComment,
  solveIssue,
  stateOf,
} from '@/lib/solutions';
import { play } from '@/lib/sound';
import { showTime, words } from '@/lib/words';
import { Changes } from './changes';
import { Decide } from './decide';
import { Editor } from './editor';

const w = words.solution;

/** One change to the work, before and after. Every change that BRAINS suggests is decided here. */
export function SolutionPage({ project, id }: { project: string; id: string }) {
  return <Frame wide>{() => <Review key={id} project={project} id={id} />}</Frame>;
}

function Review({ project, id }: { project: string; id: string }) {
  const looking = isLook(project);
  const store = useQueryClient();
  const calls = solutionApi(project, id);
  const key = solutionKey(project, id);
  const { data, error, refetch } = useQuery({
    queryKey: key,
    queryFn: calls.show,
    refetchInterval: ({ state }) => (state.data?.status === 'preparing' ? 2000 : false),
  });
  const document = data?.document_id;
  const recon = useQuery({
    queryKey: reconKey(project, document ?? ''),
    queryFn: () => showRecon(project, document ?? ''),
    enabled: !!document && !!data?.issue_id,
  });
  const [editing, setEditing] = useState(false);
  const [auto, setAuto] = useState(false);
  const [said, setSaid] = useState('');
  const box = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (said) box.current?.focus();
  }, [said]);

  const act = useMutation({
    mutationFn: (work: () => Promise<Solution>) => work(),
    // A decision changes the text, the weak points, the comments and the parts of the study.
    onSettled: () => store.invalidateQueries({ queryKey: ['projects', project] }),
  });
  const refusal = act.error instanceof Refusal ? act.error : undefined;

  if (!data) {
    if (isMissing(error)) {
      return <Missing back={`/projects/${project}`} label={words.project.briefing[1]} />;
    }
    return error ? <Fault error={error} again={refetch} /> : <Loading />;
  }
  const state = stateOf(data);
  const issue = recon.data?.issues.find((one) => one.id === data.issue_id);
  const draft = data.kind === 'draft' && document;
  const about = data.issue_id
    ? 'issue'
    : data.feedback_item_id
      ? 'comment'
      : draft
        ? 'draft'
        : 'other';
  const back =
    data.issue_id && document
      ? issuePath(project, document, data.issue_id)
      : draft
        ? `${editorPath(project, draft)}#${data.changes[0]?.target_id ?? ''}`
        : areaPath(project, data.feedback_item_id ? 'orders' : 'recon', document);

  async function approve() {
    await act.mutateAsync(calls.approve);
    play('good');
    setSaid(w.applied(w.and(updated(data?.changes ?? []))));
  }
  async function undo(anyway: boolean) {
    await act.mutateAsync(() => calls.undo(anyway));
    setSaid(w.undone);
  }
  const quietly = (work: Promise<void>) => work.catch(() => {}); // The refusal is shown below.
  return (
    <>
      {about !== 'other' && (
        <p className="mb-2">
          <Link href={back}>{w.back[about]}</Link>
        </p>
      )}
      <h1>{w.title}</h1>
      <p className="text-dust">{w.line}</p>
      <p className="mt-4 flex flex-wrap gap-x-4">
        <span className="text-dust">{w.for[about]}</span>
        {issue && <SeverityMark of={issue.severity} />}
      </p>
      <p className="max-w-prose font-semibold">{data.problem}</p>

      <div ref={box} tabIndex={-1} role="status" className="mt-4 outline-none">
        <State data={data} looking={looking} said={said} />
      </div>
      {refusal?.type === 'changed_since' ? (
        <Notice role="alert">
          <p className="mb-3">{refusal.inFull}</p>
          <div className="flex flex-wrap gap-2">
            <Button label={w.changedSince.keep} kind="quiet" onClick={() => act.reset()} />
            <Button
              label={w.changedSince.go}
              kind="quiet"
              busy={act.isPending}
              onClick={() => quietly(undo(true))}
            />
          </div>
        </Notice>
      ) : (
        refusal &&
        refusal.type !== 'out_of_date' && (
          <Notice role="alert" tone="alert">
            {refusal.inFull}
          </Notice>
        )
      )}
      {!looking && state === 'applied' && data.can_undo && refusal?.type !== 'changed_since' && (
        <Button
          kind="quiet"
          label={w.undo}
          busy={act.isPending}
          onClick={() => quietly(undo(false))}
        />
      )}
      {!looking && ['failed', 'out_of_date', 'rejected'].includes(state) && (
        <Again project={project} data={data} auto={auto} />
      )}

      {data.changes.length > 0 && (
        <>
          <h2 className="mt-6 max-w-prose font-sans! text-heading! normal-case!">
            {data.solution}
          </h2>
          <p className="mt-2 max-w-prose">{w.changes(data.changes.map(nameOf))}</p>
          {editing ? (
            <Editor
              changes={data.changes}
              save={async (change, after) => {
                store.setQueryData(key, await calls.edit(change, after));
              }}
              close={(saved) => {
                setEditing(false);
                if (saved) setSaid(w.editor.saved);
              }}
            />
          ) : (
            <Changes project={project} changes={data.changes} looking={looking} />
          )}
          <Reasons data={data} />
          {!looking && data.status === 'ready' && !editing && (
            <Decide
              again={about !== 'draft'}
              busy={act.isPending}
              approve={() => quietly(approve())}
              adjust={() => {
                setSaid('');
                setEditing(true);
              }}
              reject={(reason, another) => {
                setAuto(another);
                act.mutate(() => calls.reject(reason));
              }}
            />
          )}
        </>
      )}
    </>
  );
}

/** Such as: the text of “Methods”. */
function nameOf({ target_kind, name }: Change): string {
  if (target_kind === 'feedback_item') return w.reply(name);
  return `${w.kinds[target_kind]} ${name ? `“${name}”` : w.nameless}`;
}

function updated(changes: Change[]): string[] {
  const count = (kind: Change['target_kind']) =>
    changes.filter((one) => one.target_kind === kind).length;
  const [sections, parts, replies] = [count('section'), count('component'), count('feedback_item')];
  return [
    sections ? w.sections(sections) : '',
    parts ? w.components(parts) : '',
    replies ? w.replies(replies) : '',
  ].filter(Boolean);
}

/** Where this solution stands. */
function State({ data, looking, said }: { data: Solution; looking: boolean; said: string }) {
  const state = stateOf(data);
  switch (state) {
    case 'preparing':
      return (
        <Notice>
          <p className="font-semibold">
            <span aria-hidden="true">▸ </span>
            {w.preparing}
          </p>
          <p>{w.preparingBody}</p>
        </Notice>
      );
    case 'failed':
      return (
        <Notice tone="alert">
          <p className="font-semibold text-alert">
            <span aria-hidden="true">▲ </span>
            {w.failed}
          </p>
          <p>
            {data.error} {w.failedBody}
          </p>
        </Notice>
      );
    case 'out_of_date':
      return (
        <Notice>
          <h2>
            <Titled of={w.outOfDate} />
          </h2>
          <p>{w.outOfDateBody}</p>
        </Notice>
      );
    case 'rejected':
      return (
        <Notice tone="line">
          <p className="font-semibold">{looking ? w.rejectedThere : w.rejected}</p>
          {data.reject_reason && <p>{(looking ? w.reasonThere : w.reason)(data.reject_reason)}</p>}
        </Notice>
      );
    case 'undone':
      return (
        <Notice tone="line">
          <p className="font-semibold">{said || `${w.status.undone}.`}</p>
        </Notice>
      );
    case 'applied':
      return (
        <Notice tone="clear">
          <p className="font-semibold">
            <span aria-hidden="true" className="text-clear">
              ✓{' '}
            </span>
            {said || (data.decided_at && w.appliedOn(showTime(data.decided_at)))}
          </p>
          {said && data.issue_id && <p>{w.looking}</p>}
          {said && data.feedback_item_id && <p>{w.resolveNext}</p>}
        </Notice>
      );
    default:
      return <p className="text-dust">{said || (looking ? `${w.status.ready}.` : w.undecided)}</p>;
  }
}

function Reasons({ data }: { data: Solution }) {
  return (
    <div className="mt-6 max-w-prose">
      {data.rationale && (
        <>
          <h2>{w.why}</h2>
          <p className="mb-4">{data.rationale}</p>
        </>
      )}
      {data.remaining_weakness && (
        <>
          <h2>{w.weakness}</h2>
          <p className="mb-4">{data.remaining_weakness}</p>
        </>
      )}
      {data.alternatives.length > 0 && (
        <details className="mb-4">
          <summary className="min-h-12 cursor-pointer py-3 font-semibold">{w.others}</summary>
          <ul className="list-disc pl-6">
            {data.alternatives.map((one) => (
              <li key={one} className="mb-1">
                {one}
              </li>
            ))}
          </ul>
        </details>
      )}
    </div>
  );
}

/** Prepares the next solution for the same weak point or comment. */
function Again({
  project,
  data,
  auto,
}: {
  project: string;
  data: Solution;
  /** The researcher has asked for it already, so it starts by itself. */
  auto: boolean;
}) {
  // A comment is answered in one document. If nobody knows which, the researcher chooses there.
  const document = data.document_id ?? undefined;
  const { start, busy, problem } = usePrepare(project, document, () =>
    data.issue_id
      ? solveIssue(project, data.issue_id)
      : solveComment(project, document ?? '', data.feedback_item_id ?? ''),
  );
  const can = !!data.issue_id || (!!data.feedback_item_id && !!document);
  const waiting = useRef(auto);
  useEffect(() => {
    if (!waiting.current || !can) return;
    waiting.current = false;
    start();
  }, [can, start]);
  if (!data.issue_id && !data.feedback_item_id) return null;
  if (!can) {
    return (
      <Link href={areaPath(project, 'orders')} className={linkLook('quiet')}>
        <span className="font-label text-label font-semibold">{w.whichDocument}</span>
      </Link>
    );
  }
  const rejected = data.status === 'rejected';
  return (
    <>
      <NeedsAi>
        <Button
          label={rejected ? w.another : w.again}
          kind={rejected ? 'quiet' : 'main'}
          busy={busy}
          onClick={start}
        />
      </NeedsAi>
      {problem}
    </>
  );
}
