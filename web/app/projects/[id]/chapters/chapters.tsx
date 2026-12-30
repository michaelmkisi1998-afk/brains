'use client';

import { AreaHead } from '@/components/area-head';
import { Frame } from '@/components/frame';
import { Dossier } from '../dossier';

export function ChaptersPage({ project }: { project: string }) {
  return (
    <Frame>
      {(me) => (
        <>
          <AreaHead area="dossier" />
          <Dossier project={project} user={me.id} alone />
        </>
      )}
    </Frame>
  );
}
