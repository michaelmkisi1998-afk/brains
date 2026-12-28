'use client';

import { useQuery } from '@tanstack/react-query';
import { useEffect, useRef, useState } from 'react';
import { Blocks } from '@/components/paper';
import { canBeHeading } from '@/lib/blocks';
import { type DocumentApi, documentKey, type Line } from '@/lib/documents';
import { words } from '@/lib/words';

export const placeOf = (section: string) => `place-${section}`;

type Shared = {
  project: string;
  document: string;
  calls: DocumentApi;
  makeHeading?: (line: Line, at: number) => void;
};

/** The document as BRAINS read it, on paper. */
export function Original({
  sections,
  chosen,
  ...shared
}: Shared & { sections: Line[]; chosen?: string }) {
  return (
    <section aria-label={words.check.paper} className="paper min-w-0 lg:order-1">
      {sections.map((line) => (
        <Part key={line.id} line={line} chosen={chosen === line.id} {...shared} />
      ))}
    </section>
  );
}

function Part({
  line,
  chosen,
  project,
  document,
  calls,
  makeHeading,
}: Shared & { line: Line; chosen: boolean }) {
  const box = useRef<HTMLElement>(null);
  const [near, setNear] = useState(false);
  // A long thesis has a hundred of these, so each one is asked for only when it is close.
  useEffect(() => {
    if (!box.current || near) return;
    const watch = new IntersectionObserver(([seen]) => seen?.isIntersecting && setNear(true), {
      rootMargin: '800px',
    });
    watch.observe(box.current);
    return () => watch.disconnect();
  }, [near]);
  const { data, error, refetch } = useQuery({
    queryKey: [...documentKey(project, document), line.id, line.row_version],
    queryFn: () => calls.read(line.id),
    enabled: near,
  });
  return (
    <article ref={box} id={placeOf(line.id)} className="scroll-mt-4">
      <div
        className={`-ml-4 border-l-4 pl-3 ${chosen ? 'border-brass-dark bg-[#fdf1cf]' : 'border-transparent'}`}
      >
        {line.source_page && <p className="note">{words.paper.page(line.source_page)}</p>}
        <h2>{line.heading || <span className="note">{words.paper.noHeading}</span>}</h2>
        {line.unsure && (
          <p className="note">
            <span aria-hidden="true">▲ </span>
            {words.unsure}
          </p>
        )}
      </div>
      {data ? (
        data.blocks.length ? (
          <Blocks
            blocks={data.blocks}
            project={project}
            page={line.source_page}
            pages
            after={(block, at) =>
              makeHeading &&
              canBeHeading(block) && (
                <button
                  type="button"
                  className="note mb-2 min-h-12 cursor-pointer border border-line px-3 underline"
                  onClick={() => makeHeading(line, at)}
                >
                  {words.check.make}
                </button>
              )
            }
          />
        ) : (
          <p className="note">{words.paper.noText}</p>
        )
      ) : error ? (
        <button
          type="button"
          className="note min-h-12 cursor-pointer underline"
          onClick={() => refetch()}
        >
          {words.errors.title} {words.errors.again[1]}
        </button>
      ) : (
        <div className="min-h-40" />
      )}
    </article>
  );
}
