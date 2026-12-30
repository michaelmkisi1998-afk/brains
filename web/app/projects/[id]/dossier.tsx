'use client';

import { useQuery } from '@tanstack/react-query';
import Link from 'next/link';
import { linkLook, Titled, TwoLines } from '@/components/button';
import { Fault, Loading } from '@/components/states';
import { checkPath, type DocumentShown, editorPath, everyDocument } from '@/lib/documents';
import { isLook } from '@/lib/look';
import { unfinished } from '@/lib/upload';
import { showDate, words } from '@/lib/words';

const w = words.dossier;

const stateOf = (d: DocumentShown) =>
  d.parse_status === 'queued' || d.parse_status === 'failed'
    ? d.parse_status
    : d.source_file_id && !d.confirmed_at
      ? 'check'
      : 'ready';

/** The documents of this project, and the ways to add one. */
export function Dossier({
  project,
  user,
  alone = false,
  quiet = false,
}: {
  project: string;
  user: string;
  /** It is the whole page, which has its own title. */
  alone?: boolean;
  /** Something else on the page is the main action. */
  quiet?: boolean;
}) {
  const looking = isLook(project);
  const { data, error, refetch } = useQuery({
    queryKey: ['projects', project, 'documents'],
    queryFn: () => everyDocument(project),
  });
  const { data: onWay } = useQuery({
    queryKey: ['projects', project, 'uploads'],
    queryFn: async () => {
      const { here, elsewhere } = await unfinished(project, user);
      return [...here, ...elsewhere];
    },
    staleTime: 0,
    enabled: !looking,
  });
  const add = `/projects/${project}/chapters/new`;
  return (
    <section
      aria-label={w.title.join(', ')}
      className={alone ? '' : 'mt-10 border-t border-raised pt-6'}
    >
      {!alone && (
        <h2>
          <Titled of={w.title} />
        </h2>
      )}
      {error ? <Fault error={error} again={refetch} /> : !data && <Loading />}
      {data?.length === 0 && <p className="mt-2">{looking ? w.noneThere : w.none}</p>}
      {!!data?.length && (
        <ul className="mt-4 border-t border-raised">
          {data.map((each) => {
            const state = stateOf(each);
            const to = state === 'ready' ? editorPath : checkPath;
            return (
              <li key={each.id} className="border-b border-raised">
                <Link
                  href={to(project, each.id)}
                  className="flex min-h-12 flex-wrap items-baseline justify-between gap-x-6 px-3 py-3 text-bone no-underline hover:bg-panel"
                >
                  <span className="min-w-0 font-semibold">{each.title}</span>
                  <span className="text-small text-dust">
                    {looking && state === 'ready' ? '' : `${w.states[state]} · `}{' '}
                    {words.kinds[each.kind]} · {showDate(each.created_at)}
                  </span>
                </Link>
              </li>
            );
          })}
        </ul>
      )}
      {onWay?.map((each) => (
        <p key={each.key} className="mt-4">
          {w.onWay(each.name)} <Link href={add}>{w.seeOnWay}</Link>
        </p>
      ))}
      {!looking && (
        <div className="mt-6 flex flex-wrap gap-3">
          <Link href={add} className={linkLook(quiet ? 'quiet' : 'main')}>
            <TwoLines of={w.bring} />
          </Link>
          <Link href={`/projects/${project}/chapters/empty`} className={linkLook('quiet')}>
            <TwoLines of={w.empty} />
          </Link>
        </div>
      )}
    </section>
  );
}
