'use client';

import { useQueryClient } from '@tanstack/react-query';
import Link from 'next/link';
import { useRouter } from 'next/navigation';
import { useCallback, useState } from 'react';
import { Brief } from '@/components/area-head';
import { Button, Titled } from '@/components/button';
import { Frame } from '@/components/frame';
import { Refusal } from '@/lib/api';
import { textOf } from '@/lib/blocks';
import { documentKey, editorPath, type Line } from '@/lib/documents';
import { isLook } from '@/lib/look';
import { words } from '@/lib/words';
import { OpenDocument, type Opened } from '../open-document';
import { type Fixes, Found } from './found';
import { Lost } from './lost';
import { Original, placeOf } from './original';

const w = words.check;

export function Check({ project, document }: { project: string; document: string }) {
  return (
    <Frame wide>
      {() => (
        <OpenDocument project={project} document={document}>
          {(opened) => <Desk project={project} {...opened} />}
        </OpenDocument>
      )}
    </Frame>
  );
}

type Undo = { heading: string; before: string; at: number; level: number };

function Desk({ project, document, sections, calls }: Opened & { project: string }) {
  const looking = isLook(project);
  const [chosen, setChosen] = useState<string>();
  const [missed, setMissed] = useState(false);
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState<string>();
  const [undo, setUndo] = useState<Undo>();
  const store = useQueryClient();
  const router = useRouter();
  const key = documentKey(project, document.id);

  const choose = useCallback((id: string) => {
    setChosen(id);
    // A long jump through pages that are still loading would miss its place if it were smooth.
    window.document.getElementById(placeOf(id))?.scrollIntoView({ block: 'start' });
  }, []);

  /** Runs one correction. True if it was made. The list on screen is always what BRAINS has. */
  async function fix(work: () => Promise<unknown>): Promise<boolean> {
    if (busy) return false;
    setBusy(true);
    setProblem(undefined);
    setUndo(undefined);
    try {
      await work();
      return true;
    } catch (error) {
      if (!(error instanceof Refusal)) throw error;
      setProblem(error.status === 412 ? w.changed : error.inFull);
      return false;
    } finally {
      await store.invalidateQueries({ queryKey: key, exact: true }).catch(() => {});
      setBusy(false);
    }
  }

  const fixes: Fixes = {
    correct: (line) => fix(() => calls.looksRight(line.id, line.row_version)),
    edit: (line, heading, level) =>
      fix(async () => {
        const now = await calls.read(line.id);
        if (now.row_version !== line.row_version) throw new Refusal('', 412, '', '', '');
        await calls.write(line.id, { ...textOf(now), heading, level }, line.row_version);
        if (line.unsure && heading === line.heading) {
          const { row_version } = await calls.read(line.id);
          await calls.looksRight(line.id, row_version);
        }
      }),
    not: (line) =>
      fix(async () => {
        const above = sections[sections.indexOf(line) - 1] as Line;
        const at = (await calls.read(above.id)).blocks.length;
        await calls.join(line.id, line.row_version);
        if (line.heading) {
          setUndo({ heading: line.heading, before: above.id, at, level: line.level });
        }
        choose(above.id);
      }),
  };

  async function putBack({ before, at, level }: Undo) {
    await fix(async () => {
      const { row_version } = await calls.read(before);
      const lines = await calls.split(before, row_version, at, level);
      const back = lines[lines.findIndex((line) => line.id === before) + 1];
      if (back) setChosen(back.id);
    });
  }

  const makeHeading = (line: Line, at: number) =>
    fix(async () => {
      const lines = await calls.split(line.id, line.row_version, at, line.level);
      const made = lines[lines.findIndex((each) => each.id === line.id) + 1];
      if (made) setChosen(made.id);
    });

  const start = () =>
    fix(async () => {
      if (!document.confirmed_at) await calls.confirm();
      router.push(editorPath(project, document.id));
    });

  return (
    <>
      <p className="mb-2">
        <Link href={`/projects/${project}`}>{words.project.briefing[1]}</Link>
      </p>
      <h1>{w.title}</h1>
      <p className="text-dust">{w.line}</p>
      {!looking && <Brief>{w.help}</Brief>}
      <Lost project={project} document={document} />
      <div className="mt-6 grid gap-6 lg:grid-cols-[minmax(0,1fr)_24rem]">
        <section aria-label={w.found.join(', ')} className="lg:order-2">
          <div className="lg:sticky lg:top-4 lg:max-h-[calc(100dvh-2rem)] lg:overflow-y-auto">
            <h2>
              <Titled of={w.found} />
            </h2>
            <p role="status" className="mb-3 text-dust">
              {w.unsure(sections.filter((line) => line.unsure).length)}
            </p>
            {problem && (
              <p role="alert" className="mb-3 border-l-[3px] border-alert bg-panel p-3">
                {problem}
              </p>
            )}
            {undo && (
              <div role="status" className="mb-3 bg-panel p-3">
                <p className="mb-2">{w.joined(undo.heading)}</p>
                <Button label={w.undo} kind="quiet" onClick={() => putBack(undo)} />
              </div>
            )}
            <Found
              sections={sections}
              chosen={chosen}
              choose={choose}
              fixes={looking ? undefined : fixes}
              busy={busy}
            />
            {looking ? (
              <p className="mt-4">
                <Link href={editorPath(project, document.id)}>{words.editor.reading}</Link>
              </p>
            ) : (
              <>
                <div className="mt-4 border-t border-raised pt-4">
                  <label className="flex min-h-12 cursor-pointer items-center gap-3">
                    <input
                      type="checkbox"
                      className="size-5 shrink-0 accent-brass"
                      checked={missed}
                      onChange={(e) => setMissed(e.target.checked)}
                    />
                    {w.missed}
                  </label>
                  <p className="text-small text-dust">{w.missedHint}</p>
                </div>
                <div className="mt-4 pb-2">
                  {document.confirmed_at && <p className="mb-2">{w.confirmed}</p>}
                  <Button
                    label={document.confirmed_at ? w.open : w.confirm}
                    busy={busy}
                    onClick={start}
                  />
                </div>
              </>
            )}
          </div>
        </section>
        <Original
          project={project}
          document={document.id}
          sections={sections}
          calls={calls}
          chosen={chosen}
          makeHeading={missed ? makeHeading : undefined}
        />
      </div>
    </>
  );
}
