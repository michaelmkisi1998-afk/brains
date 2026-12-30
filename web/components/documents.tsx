'use client';

import { useQueries, useQuery } from '@tanstack/react-query';
import Link from 'next/link';
import { usePathname, useSearchParams } from 'next/navigation';
import type { ReactNode } from 'react';
import type { Area } from '@/lib/areas';
import { areaPath } from '@/lib/areas';
import {
  type DocumentShown,
  documentApi,
  documentKey,
  everyDocument,
  type Line,
} from '@/lib/documents';
import { isLook } from '@/lib/look';
import { words } from '@/lib/words';
import { AreaHead, Brief } from './area-head';
import { linkLook, TwoLines } from './button';
import { Choice } from './form';
import { Fault, isMissing, Loading, Missing } from './states';

/** The words after the ? in the address. A change is a step that the browser can go back from. */
export function useAddress() {
  const query = useSearchParams();
  const path = usePathname();
  return {
    get: (name: string) => query.get(name) ?? undefined,
    go: (changes: Record<string, string | undefined>) => {
      const next = new URLSearchParams(query);
      for (const [name, value] of Object.entries(changes)) {
        if (value) next.set(name, value);
        else next.delete(name);
      }
      window.history.pushState(null, '', `${path}?${next}`);
    },
  };
}

/** The documents that have a text, and the one that the address names, or else the first. */
export function useDocuments(project: string) {
  const { get, go } = useAddress();
  const { data, error, refetch } = useQuery({
    queryKey: ['projects', project, 'documents'],
    queryFn: () => everyDocument(project),
  });
  const written = data?.filter((d) => d.parse_status !== 'queued' && d.parse_status !== 'failed');
  return {
    written,
    document: written?.find((d) => d.id === get('document')) ?? written?.[0],
    choose: (document: string) => go({ document, issue: undefined }),
    /** Instead of the page, while the list is not here. */
    instead: written ? null : isMissing(error) ? (
      <Missing back={isLook(project) ? '/admin/people' : '/home'} />
    ) : error ? (
      <Fault error={error} again={refetch} />
    ) : (
      <Loading />
    ),
  };
}

export type Place = Line & { document: DocumentShown };

/** Every section of every document, to choose from and to link to. */
export function useSections(project: string, documents: DocumentShown[]): Place[] {
  return useQueries({
    queries: documents.map((one) => ({
      queryKey: documentKey(project, one.id),
      queryFn: () => documentApi(project, one.id).show(),
    })),
    combine: (all) =>
      all.flatMap(({ data }) =>
        data ? data.sections.map((line) => ({ ...line, document: data.document })) : [],
      ),
  });
}

/** The heading of a section. With more documents, the title of its document stands first. */
export const placeName = ({ heading, document }: Place, many: boolean) =>
  `${many ? `${document.title}: ` : ''}${heading || words.paper.noHeading}`;

export function DocumentChoice({
  written,
  document,
  choose,
}: {
  written: DocumentShown[];
  document: DocumentShown;
  choose: (id: string) => void;
}) {
  if (written.length < 2) return <p className="mb-4 font-semibold">{document.title}</p>;
  return (
    <div className="max-w-xl">
      <Choice
        id="document"
        label={<span className="font-semibold">{words.document}</span>}
        options={Object.fromEntries(written.map((d) => [d.id, d.title]))}
        value={document.id}
        onChange={(e) => choose(e.target.value)}
      />
    </div>
  );
}

/** A page about one document: its name, which document, and what to do if there is none. */
export function ForDocument({
  project,
  area,
  help,
  children,
}: {
  project: string;
  area: Area;
  help: string;
  children: (document: DocumentShown) => ReactNode;
}) {
  const { written, document, choose, instead } = useDocuments(project);
  if (!written) return instead;
  const looking = isLook(project);
  return (
    <>
      <AreaHead area={area} />
      {!looking && <Brief>{help}</Brief>}
      {document ? (
        <>
          <DocumentChoice written={written} document={document} choose={choose} />
          {children(document)}
        </>
      ) : (
        <>
          <p className="mb-4">{looking ? words.noDocument.theirs : words.noDocument.mine}</p>
          {!looking && (
            <Link href={areaPath(project, 'dossier')} className={linkLook()}>
              <TwoLines of={words.noDocument.go} />
            </Link>
          )}
        </>
      )}
    </>
  );
}
