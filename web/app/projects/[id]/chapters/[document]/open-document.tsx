'use client';

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import Link from 'next/link';
import { type ReactNode, useMemo } from 'react';
import { Button } from '@/components/button';
import { Fault, Loading } from '@/components/states';
import { Refusal } from '@/lib/api';
import {
  type DocumentApi,
  type DocumentShown,
  documentApi,
  documentKey,
  type Line,
  makeDocument,
} from '@/lib/documents';
import { words } from '@/lib/words';
import { Steps } from '../new/steps';

export type Opened = { document: DocumentShown; sections: Line[]; calls: DocumentApi };

/** Shows how far the reading is, or what went wrong, until the document can be used. */
export function OpenDocument({
  project,
  document,
  children,
}: {
  project: string;
  document: string;
  children: (opened: Opened) => ReactNode;
}) {
  const calls = useMemo(() => documentApi(project, document), [project, document]);
  const store = useQueryClient();
  const { data, error, refetch } = useQuery({
    queryKey: documentKey(project, document),
    queryFn: calls.show,
    refetchInterval: ({ state }) => (state.data?.document.parse_status === 'queued' ? 2000 : false),
  });
  const again = useMutation({
    mutationFn: ({ kind, title, source_file_id }: DocumentShown) =>
      makeDocument(project, kind, title, source_file_id),
    onSuccess: () => store.invalidateQueries({ queryKey: documentKey(project, document) }),
  });
  if (!data) {
    if (error instanceof Refusal && (error.status === 404 || error.status === 422)) {
      return (
        <>
          <h1>{words.errors.missingTitle}</h1>
          <p className="mb-4">{words.errors.missing}</p>
          <Link href={`/projects/${project}`}>{words.project.briefing[1]}</Link>
        </>
      );
    }
    return error ? <Fault error={error} again={refetch} /> : <Loading />;
  }
  const { document: shown, sections } = data;
  if (shown.parse_status === 'parsed' || shown.parse_status === 'not_needed') {
    return children({ document: shown, sections, calls });
  }
  return (
    <>
      <p className="mb-2">
        <Link href={`/projects/${project}`}>{words.project.briefing[1]}</Link>
      </p>
      <h1 className="mb-6 font-label! normal-case!">{shown.title}</h1>
      {shown.parse_status === 'queued' ? (
        <Steps name={shown.title} progress={{ step: 'reading', waiting: !!error }} />
      ) : (
        <div role="alert" className="max-w-2xl border-l-[3px] border-alert bg-panel p-6">
          <h2 className="text-alert">{words.upload.failed}</h2>
          <p className="mb-4">{shown.parse_error}</p>
          {again.error instanceof Refusal && <p className="mb-4">{again.error.detail}</p>}
          <div className="flex flex-wrap items-center gap-4">
            <Button
              label={words.errors.again}
              busy={again.isPending}
              onClick={() => again.mutate(shown)}
            />
            <Link href={`/projects/${project}/chapters/new`}>{words.upload.other}</Link>
          </div>
        </div>
      )}
    </>
  );
}
