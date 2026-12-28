'use client';

import { useQueryClient } from '@tanstack/react-query';
import { useRouter } from 'next/navigation';
import { type ReactNode, useEffect, useRef, useState } from 'react';
import { Button } from '@/components/button';
import { Choice, type Errors, Field, Problems, useSend } from '@/components/form';
import { Refusal } from '@/lib/api';
import { type DocumentApi, type DocumentShown, documentKey, type Kind } from '@/lib/documents';
import { exportsPath, startExport } from '@/lib/exports';
import { words } from '@/lib/words';
import type { Savers } from './use-savers';

const w = words.rename;

/** The title and kind of the document, and the way out to Word and PDF. */
export function TitleBar({
  project,
  document,
  calls,
  savers,
  say,
  children,
}: {
  project: string;
  document: DocumentShown;
  calls: DocumentApi;
  savers: Savers;
  say: (text: string) => void;
  children: ReactNode;
}) {
  const [renaming, setRenaming] = useState(false);
  const [busy, setBusy] = useState(false);
  const router = useRouter();
  const title = useRef<HTMLHeadingElement>(null);
  const back = useRef(false);
  // After the title is drawn again, however long that takes.
  useEffect(() => {
    if (renaming || !back.current) return;
    back.current = false;
    title.current?.focus();
  }, [renaming]);

  /** What is typed goes first, because the files are made from what BRAINS has. */
  async function extract() {
    setBusy(true);
    say('');
    try {
      if (!(await savers.saveAll())) return say(words.exports.notSaved);
      await startExport(project, document.id);
      router.push(exportsPath(project, document.id));
    } catch (error) {
      if (!(error instanceof Refusal)) throw error;
      say(error.inFull);
    } finally {
      setBusy(false);
    }
  }
  if (renaming) {
    return (
      <Rename
        project={project}
        document={document}
        calls={calls}
        close={() => {
          back.current = true;
          setRenaming(false);
        }}
      />
    );
  }
  return (
    <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
      <h1
        ref={title}
        tabIndex={-1}
        className="min-w-0 font-label! text-heading! normal-case! outline-none"
      >
        {document.title}
      </h1>
      <div className="flex flex-wrap gap-2">
        <Button kind="quiet" label={w.open} onClick={() => setRenaming(true)} />
        <Button kind="quiet" label={words.exports.button} busy={busy} onClick={extract} />
        {children}
      </div>
    </div>
  );
}

function Rename({
  project,
  document,
  calls,
  close,
}: {
  project: string;
  document: DocumentShown;
  calls: DocumentApi;
  close: () => void;
}) {
  const [title, setTitle] = useState(document.title);
  const [kind, setKind] = useState<Kind>(document.kind);
  const store = useQueryClient();
  const box = useRef<HTMLFormElement>(null);
  useEffect(() => box.current?.querySelector('input')?.focus(), []);
  const form = useSend(
    () => (title.trim() ? ({} as Errors) : { 'document-title': words.upload.noTitle }),
    async () => {
      await calls.change({ title: title.trim(), kind });
      await Promise.all([
        store.invalidateQueries({ queryKey: documentKey(project, document.id), exact: true }),
        store.invalidateQueries({ queryKey: ['projects', project, 'documents'], exact: true }),
      ]);
      close();
    },
  );
  return (
    <>
      <h1 className="sr-only">{document.title}</h1>
      <form
        ref={box}
        noValidate
        onSubmit={form.submit}
        onKeyDown={(e) => e.key === 'Escape' && close()}
        className="mb-4 max-w-2xl bg-panel p-4"
      >
        <Problems form={form} />
        <Field
          id="document-title"
          label={w.title}
          maxLength={500}
          value={title}
          onChange={(e) => setTitle(e.target.value)}
          error={form.errors['document-title']}
        />
        <Choice
          id="document-kind"
          label={<span className="font-semibold">{w.kind}</span>}
          options={words.kinds}
          value={kind}
          onChange={(e) => setKind(e.target.value as Kind)}
        />
        <div className="flex flex-wrap gap-2">
          <Button type="submit" label={w.save} kind="quiet" busy={form.busy} />
          <Button label={w.cancel} kind="quiet" onClick={close} />
        </div>
      </form>
    </>
  );
}
