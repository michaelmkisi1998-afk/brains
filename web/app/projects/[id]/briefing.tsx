'use client';

import { useQuery } from '@tanstack/react-query';
import Link from 'next/link';
import { linkLook, TwoLines } from '@/components/button';
import { Frame } from '@/components/frame';
import { Fault, isMissing, Loading, Missing } from '@/components/states';
import { api, ask } from '@/lib/api';
import { isLook } from '@/lib/look';
import { showDate, words } from '@/lib/words';
import { Dossier } from './dossier';

export function Briefing({ id }: { id: string }) {
  return <Frame>{(me) => <Overview id={id} user={me.id} />}</Frame>;
}

function Overview({ id, user }: { id: string; user: string }) {
  const { data, error, refetch } = useQuery({
    queryKey: ['projects', id],
    queryFn: () =>
      ask(api.GET('/api/v1/projects/{project_id}', { params: { path: { project_id: id } } })),
  });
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
      <dl className="mt-6 grid max-w-xl grid-cols-[auto_1fr] gap-x-6 gap-y-2">
        <dt className="text-dust">{words.project.began}</dt>
        <dd>{words.launch.points[data.starting_point]}</dd>
        <dt className="text-dust">{words.project.made}</dt>
        <dd>{showDate(data.created_at)}</dd>
      </dl>
      <Dossier project={id} user={user} />
      <nav
        aria-label={words.project.areas}
        className="mt-10 flex flex-wrap gap-3 border-t border-raised pt-6"
      >
        <Link href={`/projects/${id}/rules`} className={linkLook('quiet')}>
          <TwoLines of={words.rules.link} />
        </Link>
        <Link href={`/projects/${id}/exports`} className={linkLook('quiet')}>
          <TwoLines of={words.exports.link} />
        </Link>
      </nav>
    </>
  );
}
