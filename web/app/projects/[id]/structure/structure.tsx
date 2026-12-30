'use client';

import { useQuery } from '@tanstack/react-query';
import { useState } from 'react';
import { AreaHead, Brief } from '@/components/area-head';
import { Button, Titled } from '@/components/button';
import { useDocuments, useSections } from '@/components/documents';
import { Frame } from '@/components/frame';
import { useSaid } from '@/components/said';
import { Fault, isMissing, Loading, Missing } from '@/components/states';
import { isLook } from '@/lib/look';
import { inOrder, namesOf, studyApi, studyKey } from '@/lib/research';
import { words } from '@/lib/words';
import { Gaps, OutOfDate } from './attention';
import { OperationMap } from './map';
import { OnePart } from './part';
import { PartForm } from './part-form';

const w = words.research;

export function StructurePage({ project }: { project: string }) {
  return <Frame>{() => <Desk project={project} />}</Frame>;
}

function Desk({ project }: { project: string }) {
  const looking = isLook(project);
  const { data, error, refetch } = useQuery({
    queryKey: studyKey(project),
    queryFn: () => studyApi(project).show(),
  });
  const { written } = useDocuments(project);
  const places = useSections(project, written ?? []);
  const [adding, setAdding] = useState(false);
  const { say, shown } = useSaid();
  if (isMissing(error)) return <Missing />;
  if (!data) return error ? <Fault error={error} again={refetch} /> : <Loading />;
  const parts = inOrder(data.components);
  const names = namesOf(parts);
  const waiting = parts.filter((one) => one.status === 'suggested').length;
  const shared = { project, study: data, names, places, many: (written?.length ?? 0) > 1, say };
  return (
    <>
      <AreaHead area="structure">
        {!looking && !adding && (
          <Button label={w.plan.addTitle} kind="quiet" onClick={() => setAdding(true)} />
        )}
      </AreaHead>
      {!looking && <Brief>{w.plan.help}</Brief>}
      {shown}
      {adding && <PartForm {...shared} close={() => setAdding(false)} />}
      {parts.length ? (
        <>
          <OutOfDate project={project} study={data} say={say} />
          <Gaps study={data} />
          <section aria-labelledby="map">
            <h2 id="map" className="mb-3">
              <Titled of={w.map.title} />
            </h2>
            {waiting > 0 && !looking && (
              <p className="mb-3">
                <span aria-hidden="true" className="text-intel">
                  ◇{' '}
                </span>
                {w.plan.waiting(waiting)}
              </p>
            )}
            <OperationMap
              study={data}
              list={
                <ul>
                  {parts.map((one) => (
                    <OnePart key={one.id} part={one} {...shared} />
                  ))}
                </ul>
              }
            />
          </section>
        </>
      ) : (
        <p>{looking ? w.map.noneThere : w.map.none}</p>
      )}
    </>
  );
}
