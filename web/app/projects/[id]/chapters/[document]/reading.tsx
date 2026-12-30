'use client';

import Link from 'next/link';
import { useCallback, useEffect, useState } from 'react';
import { Titled } from '@/components/button';
import type { Version } from '@/lib/documents';
import { words } from '@/lib/words';
import { Lost } from './check/lost';
import { Original, placeOf } from './check/original';
import type { Opened } from './open-document';
import { SectionLinks } from './section-list';
import { VersionShown } from './version-shown';
import { VersionList } from './versions';

const w = words.editor;

/**
 * The editor for somebody who only looks: the same document on paper, its sections and versions.
 * Nothing here can save, and nothing is kept on this device.
 */
export function Reading({ project, document, sections, calls }: Opened & { project: string }) {
  const [goal, setGoal] = useState<{ id: string } | undefined>(() => {
    const id = window.location.hash.slice(1);
    return id ? { id } : undefined;
  });
  const chosen = goal?.id;
  const [seen, setSeen] = useState<Version>();
  const choose = useCallback((id: string) => {
    setSeen(undefined);
    setGoal({ id });
  }, []);
  // After the paper is back, if a version was in its place. Each choice is a new goal.
  useEffect(() => {
    if (goal) window.document.getElementById(placeOf(goal.id))?.scrollIntoView({ block: 'start' });
  }, [goal]);
  return (
    <>
      <p className="mb-2">
        <Link href={`/projects/${project}`}>{words.project.briefing[1]}</Link>
      </p>
      <h1 className="mb-4 font-label! text-heading! normal-case!">{document.title}</h1>
      <Lost project={project} document={document} />
      <div className="mt-6 grid gap-4 lg:grid-cols-[16rem_minmax(0,1fr)] xl:grid-cols-[17rem_minmax(0,1fr)_19rem]">
        <nav aria-label={w.sections} className="min-w-0">
          <div className="lg:sticky lg:top-4">
            <h2 className="mb-2">{w.sections}</h2>
            <SectionLinks sections={sections} chosen={chosen} choose={choose} />
          </div>
        </nav>
        {seen ? (
          <div className="min-w-0">
            <VersionShown
              version={seen}
              project={project}
              calls={calls}
              leave={words.versions.leaveLook}
              close={() => setSeen(undefined)}
            />
          </div>
        ) : sections.length ? (
          <div className="min-w-0">
            <Original
              project={project}
              document={document.id}
              sections={sections}
              calls={calls}
              chosen={chosen}
            />
          </div>
        ) : (
          <p>{w.emptyThere}</p>
        )}
        <aside
          aria-label={words.versions.title.join(', ')}
          className="min-w-0 lg:col-span-2 xl:col-span-1"
        >
          <h2>
            <Titled of={words.versions.title} />
          </h2>
          <VersionList project={project} document={document.id} calls={calls} look={setSeen} />
        </aside>
      </div>
    </>
  );
}
