'use client';

import { useQuery } from '@tanstack/react-query';
import Link from 'next/link';
import { type ReactNode, useState } from 'react';
import { Button, linkLook, Titled } from '@/components/button';
import { useMe } from '@/components/frame';
import { Fault, isMissing, Loading, Missing } from '@/components/states';
import { api, ask } from '@/lib/api';
import { HQ, type Person } from '@/lib/hq';
import { lookAt } from '@/lib/look';
import { showDate, showTime, words } from '@/lib/words';
import { Logins } from '../../logins/logins';
import { useTitle } from '../../parts';
import { Standing } from '../people';
import { Actions } from './actions';
import { useProjects } from './projects';

const w = words.hq.person;

export function OnePerson({ id }: { id: string }) {
  const { data: me } = useMe();
  const { data, error, refetch } = useQuery({
    queryKey: [...HQ, 'person', id],
    queryFn: () =>
      ask(api.GET('/api/v1/hq/people/{person_id}', { params: { path: { person_id: id } } })),
  });
  if (isMissing(error)) return <Missing back="/admin/people" label={w.back} />;
  if (!data || !me) return error ? <Fault error={error} again={refetch} /> : <Loading />;
  return (
    <>
      <p className="mb-2">
        <Link href="/admin/people">{w.back}</Link>
      </p>
      <Facts person={data} />
      <Actions person={data} me={me} />
      {/* An operator owns no projects and never signs in. */}
      {data.kind === 'person' && (
        <>
          {me.is_owner && <Projects id={id} />}
          <section className="mt-10 border-t border-raised pt-6">
            <h2 className="mb-3">
              <Titled of={w.logins} />
            </h2>
            <Logins person={id} />
          </section>
        </>
      )}
    </>
  );
}

function Facts({ person }: { person: Person }) {
  const people = words.hq.people;
  const name = person.full_name ?? words.hq.unknown;
  useTitle(name);
  const { study } = person;
  const operator = person.kind === 'operator';
  const facts: [string, ReactNode][] = [
    [people.joined, showDate(person.created_at)],
    [people.seen, person.last_seen_at ? showTime(person.last_seen_at) : people.never],
    ...(operator
      ? ([
          [
            w.study,
            // Not asked for before it is chosen, because each look is written in the Logbook.
            study && (
              <Link href={`/projects/${lookAt(study.project_id)}`} prefetch={false}>
                {study.title}
              </Link>
            ),
          ],
          [
            w.researcher,
            study?.researcher_id && (
              <Link href={`/admin/people/${study.researcher_id}`} prefetch={false}>
                {study.researcher_name ?? words.hq.unknown}
              </Link>
            ),
          ],
          [w.phones, String(person.phones)],
        ] as [string, ReactNode][])
      : ([
          [w.confirmed, person.email_verified_at ? showTime(person.email_verified_at) : w.notYet],
          [w.twoStep, person.two_step_on ? w.on : w.off],
          [w.open, String(person.open_sessions)],
        ] as [string, ReactNode][])),
    [w.bannedOn, person.banned_at && showTime(person.banned_at)],
    [
      w.reason,
      person.ban_reason && `${person.ban_reason} (${person.ban_reason_shown ? w.shown : w.hidden})`,
    ],
    [w.removedOn, person.removed_at && showTime(person.removed_at)],
    [w.goneOn, person.gone_at && showDate(person.gone_at)],
  ];
  return (
    <>
      <h1 className="font-label! normal-case!">{name}</h1>
      <p className="break-all text-dust">{operator ? people.operator.join(', ') : person.email}</p>
      <p className="mt-2 font-semibold">
        <Standing person={person} />
      </p>
      <dl className="mt-4 grid max-w-2xl gap-x-6 sm:grid-cols-[auto_minmax(0,1fr)]">
        {facts.map(
          ([title, says]) =>
            says && (
              <div key={title} className="contents">
                <dt className="text-dust">{title}</dt>
                <dd className="max-sm:mb-2">{says}</dd>
              </div>
            ),
        )}
      </dl>
    </>
  );
}

function Projects({ id }: { id: string }) {
  const [asked, setAsked] = useState(false);
  const { data, error, refetch } = useProjects(id, asked);
  return (
    <section className="mt-10 border-t border-raised pt-6">
      <h2>
        <Titled of={w.projects} />
      </h2>
      <p className="text-dust">{w.projectsLine}</p>
      {!asked && !data && (
        <Button
          kind="quiet"
          label={w.showProjects}
          onClick={() => setAsked(true)}
          className="mt-3"
        />
      )}
      {error ? <Fault error={error} again={refetch} /> : asked && !data && <Loading />}
      {data?.length === 0 && <p className="mt-3">{w.noProjects}</p>}
      <ul className="mt-3 flex flex-col items-start gap-3">
        {data?.map((one) => (
          <li key={one.id} className="max-w-full">
            {/* Not asked for before it is chosen, because each look is written in the Logbook. */}
            <Link
              href={`/projects/${lookAt(one.id)}`}
              prefetch={false}
              className={linkLook('quiet')}
            >
              <span className="font-semibold">{one.title}</span>
              <span className="text-small text-dust">{showDate(one.created_at)}</span>
            </Link>
          </li>
        ))}
      </ul>
    </section>
  );
}
