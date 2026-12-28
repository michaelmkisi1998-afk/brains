'use client';

import { useMutation } from '@tanstack/react-query';
import { Button } from '@/components/button';
import { Refusal } from '@/lib/api';
import { type DocumentShown, downloadFile } from '@/lib/documents';
import { words } from '@/lib/words';

const w = words.check;

/** What the file had and BRAINS does not, and the way back to the file itself. */
export function Lost({ project, document }: { project: string; document: DocumentShown }) {
  const { lost, notes } = document.parse_warnings;
  const file = document.source_file_id;
  const get = useMutation({ mutationFn: () => downloadFile(project, file as string) });
  const some = Object.keys(lost ?? {}).length > 0;
  return (
    <div className="max-w-prose">
      {some && (
        <div className="mb-3 border-l-[3px] border-brass bg-panel p-4">
          <h2>{w.lost}</h2>
          <p>{w.lostLine(lost as Record<string, number>)}</p>
        </div>
      )}
      {!!notes?.length && (
        <div className="mb-3 border-l-[3px] border-intel bg-panel p-4">
          <h2>{w.notes}</h2>
          <ul className="list-disc pl-5">
            {notes.map((note) => (
              <li key={note}>{note}</li>
            ))}
          </ul>
        </div>
      )}
      {document.used_ocr && <p className="mb-3">{w.ocr}</p>}
      {file && (
        <>
          <Button
            label={w.download}
            kind="quiet"
            busy={get.isPending}
            onClick={() => get.mutate()}
          />
          {get.error instanceof Refusal && (
            <p role="alert" className="mt-2 text-alert">
              {get.error.title} {get.error.detail}
            </p>
          )}
        </>
      )}
    </div>
  );
}
