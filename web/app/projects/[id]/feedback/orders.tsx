'use client';

import { useQuery } from '@tanstack/react-query';
import { useState } from 'react';
import { AreaHead, Brief } from '@/components/area-head';
import { Button, Titled } from '@/components/button';
import { DocumentChoice, useDocuments, useSections } from '@/components/documents';
import { Frame } from '@/components/frame';
import { useSaid } from '@/components/said';
import { Fault, isMissing, Loading, Missing } from '@/components/states';
import { isLook } from '@/lib/look';
import { ordersApi, ordersKey } from '@/lib/orders';
import { words } from '@/lib/words';
import { AddComments } from './add-comments';
import { OneComment } from './comment';
import { Responses } from './responses';

const w = words.orders;

export function OrdersPage({ project }: { project: string }) {
  return <Frame>{() => <Desk project={project} />}</Frame>;
}

function Desk({ project }: { project: string }) {
  const looking = isLook(project);
  const { data, error, refetch } = useQuery({
    queryKey: ordersKey(project),
    queryFn: () => ordersApi(project).every(),
  });
  const { written, document, choose, instead } = useDocuments(project);
  const places = useSections(project, written ?? []);
  const [adding, setAdding] = useState(false);
  const { say, shown } = useSaid();
  if (isMissing(error)) return <Missing />;
  if (!data) return error ? <Fault error={error} again={refetch} /> : <Loading />;
  if (!written) return instead;
  const open = data.filter((one) => one.status === 'open').length;
  return (
    <>
      <AreaHead area="orders">
        {!looking && !adding && (
          <Button
            label={w.add}
            kind={data.length ? 'quiet' : 'main'}
            onClick={() => setAdding(true)}
          />
        )}
      </AreaHead>
      {!looking && <Brief>{w.help}</Brief>}
      {shown}
      {adding && (
        <AddComments
          project={project}
          places={places}
          many={written.length > 1}
          done={(n) => {
            setAdding(false);
            say(w.added(n));
          }}
          close={() => setAdding(false)}
        />
      )}
      <section aria-labelledby="comments">
        <h2 id="comments">
          <Titled of={w.list} />
        </h2>
        {data.length ? (
          <p className="text-dust">{w.counts(open, data.length)}</p>
        ) : (
          <p>{looking ? w.noneThere : w.none}</p>
        )}
        <ul className="mt-3">
          {data.map((one) => (
            <OneComment
              key={one.id}
              project={project}
              comment={one}
              places={places}
              many={written.length > 1}
              document={document?.id}
              say={say}
            />
          ))}
        </ul>
      </section>
      {document && (
        <section aria-labelledby="response-table" className="mt-10 border-t border-raised pt-6">
          <h2 id="response-table">
            <Titled of={w.table.title} />
          </h2>
          <p className="my-3 max-w-prose">{w.table.line}</p>
          <DocumentChoice written={written} document={document} choose={choose} />
          {/* A new start when comments are added, so that “there are no comments yet” goes away. */}
          <Responses
            key={`${document.id}${data.length}`}
            project={project}
            document={document.id}
          />
        </section>
      )}
    </>
  );
}
