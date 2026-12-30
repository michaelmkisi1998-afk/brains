'use client';

import { useQuery } from '@tanstack/react-query';
import Link from 'next/link';
import { linkLook, Titled, TwoLines } from '@/components/button';
import { Frame } from '@/components/frame';
import { Fault, isMissing, Loading, Missing } from '@/components/states';
import { api, ask } from '@/lib/api';
import { areaPath } from '@/lib/areas';
import { everyDocument } from '@/lib/documents';
import { isLook } from '@/lib/look';
import { nextMove, subject } from '@/lib/next-move';
import { ordersApi, ordersKey } from '@/lib/orders';
import { reconKey, showRecon } from '@/lib/recon';
import { type Study, studyApi, studyKey } from '@/lib/research';
import { showDate, words } from '@/lib/words';
import { Dossier } from './dossier';
import { NextMove, useHidden } from './next-move';
import { OperationMap } from './structure/map';

const w = words.research.map;

export function Briefing({ id }: { id: string }) {
  return <Frame>{(me) => <Overview id={id} user={me.id} />}</Frame>;
}

function Overview({ id, user }: { id: string; user: string }) {
  const { data, error, refetch } = useQuery({
    queryKey: ['projects', id],
    queryFn: () =>
      ask(api.GET('/api/v1/projects/{project_id}', { params: { path: { project_id: id } } })),
  });
  const looking = isLook(id);
  const study = useQuery({ queryKey: studyKey(id), queryFn: () => studyApi(id).show() });
  const move = useNextMove(id, study.data);
  const { hidden, hide } = useHidden(id);
  const back = !isLook(id) && <Link href="/home">{words.project.back}</Link>;
  if (isMissing(error)) {
    return isLook(id) ? (
      <Missing back="/admin/people" label={words.looking.projects} />
    ) : (
      <Missing />
    );
  }
  if (error) return <Fault error={error} again={refetch} />;
  if (!data) return <Loading />;
  return (
    <>
      {back && <p className="mb-2">{back}</p>}
      <p className="font-label text-label font-semibold uppercase text-dust">
        {words.project.briefing[0]}
        <span className="font-sans text-small font-normal normal-case">
          {' '}
          · {words.project.briefing[1]}
        </span>
      </p>
      <h1 className="font-label! normal-case!">{data.title}</h1>
      <dl className="mt-6 space-y-2">
        {[
          [words.project.began, words.launch.points[data.starting_point]],
          [words.project.made, showDate(data.created_at)],
        ].map(([name, value]) => (
          <div key={name} className="flex flex-wrap gap-x-6">
            <dt className="min-w-28 text-dust">{name}</dt>
            <dd>{value}</dd>
          </div>
        ))}
      </dl>
      {move && move.says !== hidden && <NextMove move={move} hide={() => hide(move)} />}
      <section aria-labelledby="map" className="mt-10 border-t border-raised pt-6">
        <h2 id="map">
          <Titled of={w.title} />
        </h2>
        {study.error ? (
          <Fault error={study.error} again={study.refetch} />
        ) : !study.data ? (
          <Loading />
        ) : study.data.components.length ? (
          <>
            <p className="mb-3">
              {w.summary(
                study.data.components.length,
                study.data.gaps.length,
                study.data.out_of_date.length,
              )}
            </p>
            <OperationMap study={study.data} />
          </>
        ) : (
          <p className="mt-2 max-w-prose">{looking ? w.noneThere : w.none}</p>
        )}
        <p className="mt-4">
          <Link href={areaPath(id, 'structure')} className={linkLook('quiet')}>
            <TwoLines of={looking ? w.openThere : w.open} />
          </Link>
        </p>
      </section>
      <Dossier project={id} user={user} quiet={!!move && move.says !== hidden} />
    </>
  );
}

/** Worked out when every fact is here, so that the page does not change its mind. */
function useNextMove(project: string, study?: Study) {
  const enabled = !isLook(project);
  const documents = useQuery({
    queryKey: ['projects', project, 'documents'],
    queryFn: () => everyDocument(project),
  });
  const about = documents.data && subject(documents.data)?.id;
  const recon = useQuery({
    queryKey: reconKey(project, about ?? ''),
    queryFn: () => showRecon(project, about ?? ''),
    enabled: enabled && !!about,
  });
  const orders = useQuery({
    queryKey: ordersKey(project),
    queryFn: () => ordersApi(project).every(),
    enabled,
  });
  const known = documents.data && orders.data && study && (!about || recon.data);
  if (!enabled || !known) return undefined;
  const facts = { documents: documents.data, recon: recon.data, orders: orders.data, study };
  return nextMove(project, facts);
}
