'use client';

import { useQueryClient } from '@tanstack/react-query';
import Link from 'next/link';
import { useCallback, useEffect, useState } from 'react';
import { Button } from '@/components/button';
import { Frame } from '@/components/frame';
import { checkPath, documentKey, type Version } from '@/lib/documents';
import { isLook } from '@/lib/look';
import { showTime, words } from '@/lib/words';
import { Lonely } from './lonely';
import { OpenDocument, type Opened } from './open-document';
import { Reading } from './reading';
import { SectionDesk } from './section-desk';
import { AddSection, SectionList } from './section-list';
import { TitleBar } from './title-bar';
import { useSavers } from './use-savers';
import { BringBack, VersionShown } from './version-shown';
import { Versions } from './versions';

const w = words.editor;

export function Writing({ project, document }: { project: string; document: string }) {
  return (
    <Frame wide>
      {(me) => (
        <OpenDocument project={project} document={document}>
          {(opened) =>
            isLook(project) ? (
              <Reading project={project} {...opened} />
            ) : (
              <Desk user={me.id} project={project} {...opened} />
            )
          }
        </OpenDocument>
      )}
    </Frame>
  );
}

function Desk({
  user,
  project,
  document,
  sections,
  calls,
}: Opened & { user: string; project: string }) {
  const savers = useSavers({ user, project, document: document.id, calls });
  // The address remembers the section, so opening the page again goes back to it.
  const [chosen, setChosen] = useState(() => window.location.hash.slice(1));
  const [focus, setFocus] = useState(false);
  const [said, setSaid] = useState('');
  const [seen, setSeen] = useState<Version>();
  const store = useQueryClient();

  const choose = useCallback((id: string) => {
    setChosen(id);
    setSeen(undefined);
    window.history.replaceState(null, '', `#${id}`);
  }, []);
  // A section that was removed elsewhere stays here while it holds text that was not sent.
  const kept = savers.get(chosen);
  const current =
    kept?.look.gone && kept.dirty
      ? { id: chosen }
      : (sections.find((line) => line.id === chosen) ?? sections[0]);
  // The open section stays open when others move, so that no tool ever acts on another one.
  useEffect(() => {
    if (current) setChosen(current.id);
  }, [current]);

  /** After a change to the whole document: the list, the versions and every open text. */
  const refresh = useCallback(async () => {
    await store.invalidateQueries({ queryKey: documentKey(project, document.id) });
    await savers.syncAll();
  }, [store, project, document.id, savers]);

  const waiting = savers.behind.filter((draft) => draft.section !== current?.id);
  return (
    <>
      {!focus && (
        <>
          <p className="mb-2">
            <Link href={`/projects/${project}`}>{words.project.briefing[1]}</Link>
          </p>
          <p className="font-label text-label font-semibold uppercase text-dust">
            {w.plain[0]}
            <span className="font-sans text-small font-normal normal-case"> · {w.plain[1]}</span>
          </p>
        </>
      )}
      <TitleBar project={project} document={document} calls={calls} savers={savers} say={setSaid}>
        <Button
          kind="quiet"
          label={focus ? w.unfocus : w.focus}
          aria-pressed={focus}
          onClick={() => setFocus(!focus)}
          className="max-lg:hidden"
        />
      </TitleBar>
      {document.source_file_id && !document.confirmed_at && (
        <p className="mb-4 border-l-[3px] border-brass bg-panel p-3">
          {w.unchecked} <Link href={checkPath(project, document.id)}>{w.goCheck}</Link>
        </p>
      )}
      {waiting.length > 0 && (
        <div className="mb-4 border-l-[3px] border-brass bg-panel p-3">
          <p>{w.waiting}</p>
          <ul>
            {waiting.map((draft) => (
              <li key={draft.key}>
                {sections.some((line) => line.id === draft.section) ? (
                  <button
                    type="button"
                    className="min-h-12 cursor-pointer text-left text-intel underline"
                    onClick={() => choose(draft.section)}
                  >
                    {draft.text.heading || words.paper.noHeading}, {showTime(draft.at)}
                  </button>
                ) : (
                  <Lonely
                    draft={draft}
                    after={sections.at(-1)?.id ?? null}
                    calls={calls}
                    done={async (id) => {
                      await savers.look();
                      await refresh();
                      if (id) choose(id);
                    }}
                  />
                )}
              </li>
            ))}
          </ul>
        </div>
      )}
      <div
        className={
          focus
            ? 'mx-auto max-w-4xl'
            : 'grid gap-4 lg:grid-cols-[16rem_minmax(0,1fr)] xl:grid-cols-[17rem_minmax(0,1fr)_19rem]'
        }
      >
        {!focus && (
          <SectionList
            sections={sections}
            chosen={current?.id}
            choose={choose}
            savers={savers}
            calls={calls}
            refresh={refresh}
            say={setSaid}
          />
        )}
        <div className="min-w-0">
          <p role="status" className={said ? 'mb-3 bg-panel p-3' : 'sr-only'}>
            {said}
          </p>
          {seen && (
            <VersionShown
              version={seen}
              project={project}
              calls={calls}
              close={() => setSeen(undefined)}
            >
              <BringBack
                version={seen}
                savers={savers}
                calls={calls}
                refresh={refresh}
                done={(text) => {
                  setSaid(text);
                  setSeen(undefined);
                }}
              />
            </VersionShown>
          )}
          {current && !seen && (
            <SectionDesk
              key={current.id}
              id={current.id}
              project={project}
              document={document.id}
              savers={savers}
              calls={calls}
              after={sections.at(-1)?.id ?? null}
              refresh={refresh}
              choose={choose}
              say={setSaid}
            />
          )}
          {!current && !seen && (
            <div className="bg-panel p-6">
              <p className="mb-4">{w.noSections}</p>
              <AddSection
                calls={calls}
                level={1}
                after={null}
                done={async (id) => {
                  await refresh();
                  choose(id);
                }}
              />
            </div>
          )}
        </div>
        {!focus && (
          <Versions
            project={project}
            document={document.id}
            savers={savers}
            calls={calls}
            refresh={refresh}
            say={setSaid}
            look={setSeen}
            quiet={!current}
          />
        )}
      </div>
    </>
  );
}
