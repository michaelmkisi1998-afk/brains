'use client';

import { useInfiniteQuery } from '@tanstack/react-query';
import Link from 'next/link';
import { Button, linkLook, TwoLines } from '@/components/button';
import { Frame } from '@/components/frame';
import { Fault, Loading } from '@/components/states';
import { api, ask } from '@/lib/api';
import { showDate, words } from '@/lib/words';

export function Home() {
  return <Frame>{(me) => <Operations name={me.full_name} />}</Frame>;
}

function Operations({ name }: { name: string }) {
  const { data, error, refetch, hasNextPage, fetchNextPage, isFetchingNextPage } = useInfiniteQuery(
    {
      queryKey: ['projects'],
      queryFn: ({ pageParam }) =>
        ask(api.GET('/api/v1/projects', { params: { query: { cursor: pageParam } } })),
      initialPageParam: undefined as string | undefined,
      getNextPageParam: (last) => last.next ?? undefined,
    },
  );
  const projects = data?.pages.flatMap((p) => p.items) ?? [];
  return (
    <>
      <h1>{words.home.hello(name)}</h1>
      {!data ? (
        <div className="mt-8">{error ? <Fault error={error} again={refetch} /> : <Loading />}</div>
      ) : projects.length === 0 ? (
        <>
          <p className="mb-8 text-dust">{words.home.first}</p>
          <ul className="grid gap-4 md:grid-cols-3">
            {words.ways.map((way) => (
              <li key={way.start}>
                <Link
                  href={`/projects/new?start=${way.start}`}
                  className="flex h-full flex-col border border-line bg-panel p-6 text-bone no-underline hover:bg-raised"
                >
                  <TwoLines of={[way.title, way.line]} />
                  <span className="mt-4 text-dust">{way.body}</span>
                </Link>
              </li>
            ))}
          </ul>
        </>
      ) : (
        <>
          <p className="mb-8 text-dust">{words.home.back}</p>
          <div className="mb-4 flex flex-wrap items-end justify-between gap-4">
            <h2>
              {words.home.operations[0]}
              <span className="block font-sans text-small font-normal text-dust normal-case">
                {words.home.operations[1]}
              </span>
            </h2>
            <Link href="/projects/new" className={linkLook()}>
              <TwoLines of={words.home.launch} />
            </Link>
          </div>
          <ul className="border-t border-raised">
            {projects.map((project) => (
              <li key={project.id} className="border-b border-raised">
                <Link
                  href={`/projects/${project.id}`}
                  className="flex min-h-12 flex-wrap items-baseline justify-between gap-x-6 px-3 py-3 text-bone no-underline hover:bg-panel"
                >
                  <span className="min-w-0 font-semibold">{project.title}</span>
                  <span className="text-small text-dust">
                    {words.home.made} {showDate(project.created_at)}
                  </span>
                </Link>
              </li>
            ))}
          </ul>
          {hasNextPage && (
            <Button
              label={words.home.more}
              kind="quiet"
              busy={isFetchingNextPage}
              onClick={() => fetchNextPage()}
              className="mt-4"
            />
          )}
        </>
      )}
    </>
  );
}
