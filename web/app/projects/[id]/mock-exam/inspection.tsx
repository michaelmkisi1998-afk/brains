'use client';

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import Link from 'next/link';
import { type ReactNode, useEffect, useRef } from 'react';
import { Notice } from '@/components/area-head';
import { Button, linkLook, Titled } from '@/components/button';
import { ForDocument } from '@/components/documents';
import { Frame } from '@/components/frame';
import { aiKey, NeedsAi } from '@/components/needs-ai';
import { Fault, Loading } from '@/components/states';
import { Refusal } from '@/lib/api';
import { areaPath } from '@/lib/areas';
import { isLook } from '@/lib/look';
import {
  inspectionKey,
  issuePath,
  type Loss,
  type Score,
  showInspection,
  startInspection,
} from '@/lib/recon';
import { play } from '@/lib/sound';
import { showTime, words } from '@/lib/words';

const w = words.inspection;
const number = new Intl.NumberFormat('en-GB', { maximumFractionDigits: 1 });
const marks = (n: number) => number.format(n);

export function InspectionPage({ project }: { project: string }) {
  return (
    <Frame>
      {() => (
        <ForDocument project={project} area="inspection" help={w.help}>
          {(document) => <Desk key={document.id} project={project} document={document.id} />}
        </ForDocument>
      )}
    </Frame>
  );
}

function Desk({ project, document }: { project: string; document: string }) {
  const looking = isLook(project);
  const store = useQueryClient();
  const key = inspectionKey(project, document);
  const { data, error, refetch } = useQuery({
    queryKey: key,
    queryFn: () => showInspection(project, document),
    refetchInterval: ({ state }) => (state.data?.being_marked ? 2000 : false),
  });
  const run = useMutation({
    mutationFn: () => startInspection(project, document),
    onSuccess: (now) => store.setQueryData(key, now),
    onError: () => store.invalidateQueries({ queryKey: aiKey }),
  });
  const busy = !!data?.being_marked;
  const before = useRef(busy);
  useEffect(() => {
    if (before.current && !busy) play(data?.error ? 'error' : 'comms');
    before.current = busy;
  }, [busy, data]);
  if (!data) return error ? <Fault error={error} again={refetch} /> : <Loading />;
  const { score, older } = data;
  const refusal = run.error instanceof Refusal ? run.error : undefined;
  return (
    <>
      {!looking && !busy && refusal?.type !== 'recon_first' && (
        <div className="mb-4">
          <NeedsAi>
            <Button
              label={score ? w.again : w.run}
              kind={score && !score.changed_since && !data.error ? 'quiet' : 'main'}
              busy={run.isPending}
              onClick={() => run.mutate()}
            />
          </NeedsAi>
        </div>
      )}
      {refusal &&
        (refusal.type === 'recon_first' ? (
          <Notice role="alert">
            <p className="mb-3">{refusal.inFull}</p>
            <Link href={areaPath(project, 'recon', document)} className={linkLook()}>
              <span className="font-label text-label font-semibold">{w.reconFirst}</span>
            </Link>
          </Notice>
        ) : (
          <Notice role="alert" tone="alert">
            {refusal.inFull}
          </Notice>
        ))}
      <div role="status">
        {busy && (
          <Notice>
            <p className="font-semibold">{w.working}</p>
            <p>{w.workingBody}</p>
          </Notice>
        )}
        {data.error && (
          <Notice tone="alert">
            <p className="font-semibold text-alert">
              <span aria-hidden="true">▲ </span>
              {w.failed}
            </p>
            <p>{data.error}</p>
          </Notice>
        )}
        {score?.changed_since && !looking && <Notice>{w.changed}</Notice>}
      </div>
      {!score && !busy && <p>{looking ? w.noneThere : w.none}</p>}
      {score && <Sheet project={project} document={document} score={score} />}
      {older.length > 0 && (
        <section className="mt-10">
          <h2>
            <Titled of={w.older} />
          </h2>
          <ul className="mt-2">
            {older.map((one) => (
              <li key={one.created_at}>
                {w.olderLine(marks(one.score), showTime(one.created_at), one.version)}
              </li>
            ))}
          </ul>
        </section>
      )}
    </>
  );
}

function Sheet({ project, document, score }: { project: string; document: string; score: Score }) {
  const shared = { project, document };
  return (
    <>
      <section aria-labelledby="score" className="border-l-[3px] border-line bg-panel p-4 sm:p-6">
        {/* The label is as large as the score and the title, so that nobody can miss it. */}
        <h2
          id="score"
          className="font-label! text-[clamp(1.875rem,6vw,var(--text-title))]! leading-[1.12]! normal-case!"
        >
          {w.outOf(marks(score.score))}
          <span className="block">{score.label}</span>
        </h2>
        <p className="mt-3">{w.counted(marks(score.awarded), marks(score.available))}</p>
        <p>{score.sheet_of ? w.sheet.school(score.sheet_of) : w.sheet.common}</p>
        <p className="text-small text-dust">{w.on(showTime(score.created_at), score.version)}</p>
      </section>

      <section aria-labelledby="first" className="mt-8">
        <h2 id="first">
          <Titled of={w.first} />
        </h2>
        {score.fix_first.length ? (
          <ol className="mt-2 border-t border-raised">
            {score.fix_first.map((loss) => (
              <OneLoss key={loss.id} loss={loss} {...shared}>
                {loss.part}
              </OneLoss>
            ))}
          </ol>
        ) : (
          <p className="mt-1">{w.firstNone}</p>
        )}
      </section>

      <section aria-labelledby="parts" className="mt-8">
        <h2 id="parts">
          <Titled of={w.parts} />
        </h2>
        <ul className="mt-2">
          {score.parts.map((part) => (
            <li key={part.part} className="mb-4 bg-panel p-4">
              <h3 className="flex flex-wrap justify-between gap-x-6 font-semibold">
                <span className="min-w-0">{part.part}</span>
                <span className="tabular-nums">{w.of(marks(part.awarded), marks(part.marks))}</span>
              </h3>
              {part.losses.length ? (
                <ul className="mt-2 border-t border-raised">
                  {part.losses.map((loss) => (
                    <OneLoss key={loss.id} loss={loss} {...shared} />
                  ))}
                </ul>
              ) : (
                <p className="text-dust">{w.full}</p>
              )}
            </li>
          ))}
        </ul>
      </section>

      {score.not_counted.length > 0 && (
        <section aria-labelledby="later" className="mt-8 max-w-prose">
          <h2 id="later">
            <Titled of={w.notCounted} />
          </h2>
          <p className="mt-1">{w.notCountedBody}</p>
          <ul className="mt-2 list-disc pl-6">
            {score.not_counted.map((part) => (
              <li key={part}>{part}</li>
            ))}
          </ul>
        </section>
      )}
    </>
  );
}

function OneLoss({
  loss,
  project,
  document,
  children,
}: {
  loss: Loss;
  project: string;
  document: string;
  children?: ReactNode;
}) {
  const place = [loss.place, loss.page && words.recon.page(loss.page)].filter(Boolean).join(', ');
  return (
    <li className="border-b border-raised py-3">
      {children && <p className="font-semibold">{children}</p>}
      <p>
        <span className="font-semibold tabular-nums">{w.lost(marks(loss.marks))}: </span>
        {loss.reason}
      </p>
      <p className="flex flex-wrap items-center gap-x-4 text-small text-dust">
        {place}
        {loss.settled && (
          <span>
            <span aria-hidden="true" className="text-clear">
              ✓{' '}
            </span>
            {w.settled}
          </span>
        )}
        {loss.issue_id && (
          <Link
            href={issuePath(project, document, loss.issue_id)}
            aria-label={`${w.fix}: ${loss.reason}`}
            className="inline-flex min-h-12 items-center text-body"
          >
            {w.fix}
          </Link>
        )}
      </p>
    </li>
  );
}
