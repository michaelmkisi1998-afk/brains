'use client';

import { useQuery, useQueryClient } from '@tanstack/react-query';
import { useState } from 'react';
import { AreaHead, Brief } from '@/components/area-head';
import { Titled } from '@/components/button';
import { Frame } from '@/components/frame';
import { useSaid } from '@/components/said';
import { Fault, isMissing, Loading, Missing } from '@/components/states';
import { isLook } from '@/lib/look';
import { plansApi, type Size, showNumber, sizesKey } from '@/lib/plans';
import { doiLink, libraryKey, sourcesApi } from '@/lib/sources';
import { showTime, words } from '@/lib/words';
import { Calculator } from './calculator';
import { Working } from './working';

const w = words.size;

export function SizePage({ project }: { project: string }) {
  return <Frame>{() => <Desk project={project} />}</Frame>;
}

function Desk({ project }: { project: string }) {
  const looking = isLook(project);
  const store = useQueryClient();
  const { say, shown } = useSaid();
  const [turn, setTurn] = useState(0);
  const { data, error, refetch } = useQuery({
    queryKey: sizesKey(project),
    queryFn: plansApi(project).sizes,
  });
  // Only for the names of the sources. Without them the page still works.
  const library = useQuery({ queryKey: libraryKey(project), queryFn: sourcesApi(project).every });
  if (isMissing(error)) return <Missing />;
  if (!data) return error ? <Fault error={error} again={refetch} /> : <Loading />;
  const titles = Object.fromEntries(
    (library.data?.items ?? []).map((one) => [one.id, one.details.title]),
  );
  return (
    <>
      <AreaHead area="size" />
      {!looking && <Brief>{w.help}</Brief>}
      {shown}
      {!looking && (
        <Calculator
          key={turn}
          project={project}
          titles={titles}
          kept={async () => {
            await store.invalidateQueries({ queryKey: sizesKey(project) });
            setTurn(turn + 1);
            say(w.kept);
          }}
        />
      )}
      <section className="mt-10">
        <h2 className="mb-2">
          <Titled of={w.list} />
        </h2>
        {data.items.length ? (
          <ol>
            {data.items.map((one, n) => (
              <Kept key={one.id} size={one} newest={n === 0} titles={titles} />
            ))}
          </ol>
        ) : (
          <p>{looking ? w.noneThere : w.none}</p>
        )}
      </section>
      <section className="mt-10">
        <h2 className="mb-2">
          <Titled of={w.talks} />
        </h2>
        {data.saturation.map((one) => (
          <p key={one.kind}>
            {w.talksKinds[one.kind]}: <strong>{w.range(one.least, one.most)}</strong>
          </p>
        ))}
        {data.saturation[0] && (
          <div className="mt-2 max-w-prose">
            <p>{data.saturation[0].advice}</p>
            <p className="mt-2 text-small text-dust">
              {w.from}: {data.saturation[0].source}{' '}
              <a
                href={doiLink(data.saturation[0].doi)}
                target="_blank"
                rel="noopener noreferrer"
                className="inline-flex min-h-12 items-center"
              >
                {words.rules.open} ({words.rules.newTab})
              </a>
            </p>
          </div>
        )}
      </section>
    </>
  );
}

function Kept({
  size,
  newest,
  titles,
}: {
  size: Size;
  newest: boolean;
  titles: Record<string, string>;
}) {
  const reference = size.reference_id ? titles[size.reference_id] : undefined;
  return (
    <li className="border-b border-raised py-3">
      <h3>
        {w.result(showNumber(size.calculation.total))}
        <span className="block text-small font-normal text-dust">
          {w.methods[size.calculation.method]} · {showTime(size.made_at)}
        </span>
      </h3>
      {newest && (
        <p className="text-small">
          <span aria-hidden="true" className="text-clear">
            ●{' '}
          </span>
          {w.newest}
        </p>
      )}
      <p className="max-w-prose whitespace-pre-line">
        {w.source}: {size.source}
      </p>
      {reference && (
        <p className="max-w-prose text-small text-dust">
          {w.reference}: {reference}
        </p>
      )}
      <Working made={size.calculation} />
    </li>
  );
}
