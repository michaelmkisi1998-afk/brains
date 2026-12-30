'use client';

import { useQuery, useQueryClient } from '@tanstack/react-query';
import Link from 'next/link';
import { useState } from 'react';
import { Brief } from '@/components/area-head';
import { Button, linkLook, Titled } from '@/components/button';
import { Choice } from '@/components/form';
import { Frame } from '@/components/frame';
import { Fault, isMissing, Loading, Missing } from '@/components/states';
import { Refusal } from '@/lib/api';
import { leftBehind } from '@/lib/device-store';
import { type DocumentShown, editorPath, everyDocument } from '@/lib/documents';
import { everyExport, exportsKey, exportsPath, startExport } from '@/lib/exports';
import { isLook } from '@/lib/look';
import { type RuleKind, rulesApi, rulesKey } from '@/lib/rules';
import { words } from '@/lib/words';
import { Mission } from './mission';
import { OneExport } from './one-export';

const w = words.exports;

export function Extraction({ project, first }: { project: string; first?: string }) {
  return <Frame>{() => <Choose project={project} first={first} />}</Frame>;
}

function Choose({ project, first }: { project: string; first?: string }) {
  const [chosen, setChosen] = useState(first);
  const { data, error, refetch } = useQuery({
    queryKey: ['projects', project, 'documents'],
    queryFn: () => everyDocument(project),
  });
  const back = `/projects/${project}`;
  if (isMissing(error)) return <Missing back={back} label={words.project.briefing[1]} />;
  if (!data) return error ? <Fault error={error} again={refetch} /> : <Loading />;
  const written = data.filter((d) => d.parse_status !== 'queued' && d.parse_status !== 'failed');
  const document = written.find((d) => d.id === chosen) ?? written[0];
  return (
    <div className="max-w-3xl">
      <p className="mb-2">
        <Link href={back}>{words.project.briefing[1]}</Link>
      </p>
      <h1>{w.title}</h1>
      <p className="text-dust">{w.line}</p>
      {!isLook(project) && <Brief>{w.help}</Brief>}
      {document ? (
        <>
          {written.length > 1 && (
            <Choice
              id="document"
              label={<span className="font-semibold">{w.document}</span>}
              options={Object.fromEntries(written.map((d) => [d.id, d.title]))}
              value={document.id}
              onChange={(e) => {
                setChosen(e.target.value);
                window.history.replaceState(null, '', exportsPath(project, e.target.value));
              }}
            />
          )}
          <Desk key={document.id} project={project} document={document} />
        </>
      ) : (
        <>
          <p className="mb-4">{isLook(project) ? words.dossier.noneThere : w.none}</p>
          <Link href={back} className={linkLook()}>
            <span className="font-label text-label font-semibold">{words.dossier.title[1]}</span>
          </Link>
        </>
      )}
    </div>
  );
}

function Desk({ project, document }: { project: string; document: DocumentShown }) {
  const looking = isLook(project);
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState('');
  const store = useQueryClient();
  const key = exportsKey(project, document.id);
  const { data, error, refetch } = useQuery({
    queryKey: key,
    queryFn: () => everyExport(project, document.id),
  });
  const kind: RuleKind = document.kind === 'proposal' ? 'proposal' : 'dissertation';
  const rules = useQuery({
    queryKey: rulesKey(project, kind),
    queryFn: () => rulesApi(project, kind).show(),
  });
  const behind = useQuery({
    queryKey: [...key, 'left behind'],
    queryFn: () => leftBehind(document.id).catch(() => []),
    staleTime: 0,
    enabled: !looking,
  });

  async function start() {
    setBusy(true);
    setProblem('');
    try {
      await startExport(project, document.id);
    } catch (error) {
      if (!(error instanceof Refusal)) throw error;
      setProblem(error.inFull);
    } finally {
      await refetch();
      await store.invalidateQueries({ queryKey: ['projects', project, 'documents', document.id] });
      setBusy(false);
    }
  }

  const [newest, ...earlier] = data ?? [];
  const shared = { project, rules: rules.data };
  return (
    <>
      <p className="my-4 flex flex-wrap items-baseline gap-x-6 gap-y-2">
        <span className="font-semibold">{document.title}</span>
        <Link href={editorPath(project, document.id)}>
          {looking ? words.editor.reading : w.editor}
        </Link>
        <Link href={`/projects/${project}/rules?kind=${kind}`}>{w.rules}</Link>
      </p>
      {!!behind.data?.length && (
        <p role="status" className="mb-4 border-l-[3px] border-brass bg-panel p-4">
          {w.unsent}
        </p>
      )}
      {problem && (
        <p role="alert" className="mb-4 border-l-[3px] border-alert bg-panel p-4">
          {problem}
        </p>
      )}
      {!looking && (
        <Button
          label={newest ? w.again : w.button}
          kind={newest && newest.status !== 'failed' ? 'quiet' : 'main'}
          busy={busy}
          onClick={start}
        />
      )}
      <div className="mt-6">
        {error ? <Fault error={error} again={refetch} /> : !data && <Loading />}
        {looking && data?.length === 0 && <p>{w.noneThere}</p>}
        {newest && <OneExport key={newest.id} first={newest} newest {...shared} />}
        {newest && (
          <Mission key={document.id} project={project} document={document} files={newest} />
        )}
      </div>
      {earlier.length > 0 && (
        <section className="mt-8">
          <h2>
            <Titled of={w.earlier} />
          </h2>
          <ul className="mt-2 border-t border-raised">
            {earlier.map((each) => (
              <li key={each.id} className="border-b border-raised">
                <OneExport first={each} {...shared} />
              </li>
            ))}
          </ul>
        </section>
      )}
    </>
  );
}
