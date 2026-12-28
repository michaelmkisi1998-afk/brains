'use client';

import { useQuery } from '@tanstack/react-query';
import Link from 'next/link';
import { Frame } from '@/components/frame';
import { Fault, Loading } from '@/components/states';
import { api, ask, Refusal } from '@/lib/api';
import { showDate, words } from '@/lib/words';
import { Dossier } from './dossier';

export function Briefing({ id }: { id: string }) {
  return <Frame>{() => <Overview id={id} />}</Frame>;
}

function Overview({ id }: { id: string }) {
  const { data, error, refetch } = useQuery({
    queryKey: ['projects', id],
    queryFn: () =>
      ask(api.GET('/api/v1/projects/{project_id}', { params: { path: { project_id: id } } })),
  });
  const back = <Link href="/home">{words.project.back}</Link>;
  if (error instanceof Refusal && (error.status === 404 || error.status === 422)) {
    return (
      <>
        <h1>{words.errors.missingTitle}</h1>
        <p className="mb-4">{words.errors.missing}</p>
        {back}
      </>
    );
  }
  if (error) return <Fault error={error} again={refetch} />;
  if (!data) return <Loading />;
  return (
    <>
      <p className="mb-2">{back}</p>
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
      <Dossier project={id} />
    </>
  );
}
