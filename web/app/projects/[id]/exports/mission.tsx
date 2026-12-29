'use client';

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useEffect, useRef } from 'react';
import { Button } from '@/components/button';
import { World } from '@/components/world';
import { Refusal } from '@/lib/api';
import { type Export, oneExport } from '@/lib/exports';
import { isLook } from '@/lib/look';
import {
  finishMission,
  missionKey,
  missionName,
  myService,
  rankName,
  type Mission as Shown,
  serviceKey,
  showMission,
} from '@/lib/missions';
import { play } from '@/lib/sound';
import { showDate, words } from '@/lib/words';
import { useBattle } from '@/lib/world';

const w = words.missions;

/** Whether this part of the research can be called finished, and the moment that it is. */
export function Mission({
  project,
  document,
  files,
}: {
  project: string;
  document: { id: string; kind: string; title: string };
  files: Export;
}) {
  const looking = isLook(project);
  const store = useQueryClient();
  const place = missionKey(project, document.id);
  // The same answer that the newest files wait for (one-export.tsx), so no second question is asked.
  const { data: newest } = useQuery({
    queryKey: ['export', project, files.id],
    queryFn: () => oneExport(project, files.id),
    initialData: files,
    enabled: false,
  });
  const state = `${newest.id} ${newest.status}`;
  const { data } = useQuery({
    queryKey: [...place, state],
    queryFn: () => showMission(project, document.id),
    staleTime: 0,
  });
  const finish = useMutation({
    mutationFn: () => finishMission(project, document.id),
    onSuccess: async (now) => {
      store.setQueryData([...place, state], now);
      await store.invalidateQueries({ queryKey: serviceKey });
    },
    onError: () => store.invalidateQueries({ queryKey: place }),
  });
  if (!data) return null; // The files are the work. A mission never stands in their way.
  if (data.finished_at) {
    return (
      <Complete mission={data} kind={document.kind} fresh={finish.isSuccess} mine={!looking} />
    );
  }
  if (looking || data.missing === 'not_exported') return null;
  const missing = data.missing ? w.missing[data.missing] : undefined;
  return (
    <section aria-labelledby="mission" className="mt-6 border-l-[3px] border-line bg-panel p-4">
      <h2 id="mission">
        {w.label}
        {missionName(document.kind) && `: ${missionName(document.kind)}`}
      </h2>
      <p className="my-2 max-w-prose">{missing ?? w.ready}</p>
      {!missing && (
        <>
          <p className="mb-4 max-w-prose text-dust">{w.careful}</p>
          <Button label={w.finish} busy={finish.isPending} onClick={() => finish.mutate()} />
        </>
      )}
      {finish.error instanceof Refusal && (
        <p role="alert" className="mt-3 text-alert">
          {finish.error.inFull}
        </p>
      )}
    </section>
  );
}

function Complete({
  mission,
  kind,
  fresh,
  mine,
}: {
  mission: Shown;
  kind: string;
  fresh: boolean;
  mine: boolean;
}) {
  const title = useRef<HTMLHeadingElement>(null);
  const battle = useBattle();
  const service = useQuery({
    queryKey: serviceKey,
    queryFn: myService,
    enabled: fresh && mine,
    staleTime: 0,
  });
  useEffect(() => {
    if (!fresh) return;
    title.current?.focus();
    play('good');
  }, [fresh]);
  return (
    <section aria-labelledby="mission" className="cut mt-6 border-t-[3px] border-brass bg-panel">
      {battle !== 'hidden' && (
        <div className="relative isolate h-[38dvh] max-h-96 min-h-40">
          <World place="victory" fixed={false} />
        </div>
      )}
      <div className="p-6">
        <h2 id="mission" ref={title} tabIndex={-1} className="font-stencil outline-none">
          {w.done}
        </h2>
        <p className="mt-2">
          {missionName(kind) && <span className="font-semibold">{missionName(kind)}. </span>}
          {w.finishedOn} {showDate(mission.finished_at as string)}
          {mission.checks > 0 && `, ${w.proof(mission.checks)}`}.
        </p>
        {service.data && <p className="mt-2">{w.nowRank(rankName(service.data.rank))}</p>}
        <p className="mt-2 max-w-prose text-dust">{w.careful}</p>
      </div>
    </section>
  );
}
