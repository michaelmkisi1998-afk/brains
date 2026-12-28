'use client';

import { useQueryClient } from '@tanstack/react-query';
import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { type Draft, drop, holdPage, keep, leftBehind, takeOver } from '@/lib/device-store';
import { type DocumentApi, documentKey } from '@/lib/documents';
import { Saver } from '@/lib/saver';

type Where = { user: string; project: string; document: string; calls: DocumentApi };

/** Looks after the text of every section that was opened on this page, until all of it is sent. */
export function useSavers({ user, project, document, calls }: Where) {
  const store = useQueryClient();
  const savers = useRef(new Map<string, Saver>());
  const [page] = useState(() => crypto.randomUUID());
  const leaving = useRef(false);
  const [behind, setBehind] = useState<Draft[]>([]);
  const [, redraw] = useState(0);

  const look = useCallback(async () => {
    const drafts = await leftBehind(document).catch(() => []);
    setBehind(drafts);
    return drafts;
  }, [document]);

  useEffect(() => {
    const all = savers.current;
    const release = holdPage(page);
    look();
    const every = (work: (saver: Saver) => unknown) => {
      for (const saver of all.values()) work(saver);
    };
    const sendAll = () => every((saver) => saver.flush());
    const hidden = () => {
      leaving.current = window.document.visibilityState === 'hidden';
      if (leaving.current) sendAll();
      else every((saver) => saver.sync());
    };
    const closing = (event: BeforeUnloadEvent) => {
      if ([...all.values()].some((saver) => saver.atRisk)) event.preventDefault();
    };
    window.document.addEventListener('visibilitychange', hidden);
    window.addEventListener('focus', hidden);
    window.addEventListener('online', sendAll);
    window.addEventListener('beforeunload', closing);
    return () => {
      window.document.removeEventListener('visibilitychange', hidden);
      window.removeEventListener('focus', hidden);
      window.removeEventListener('online', sendAll);
      window.removeEventListener('beforeunload', closing);
      // What cannot be sent now stays on this device, and the next page finds it.
      const last = [...all.values()];
      all.clear();
      Promise.all(last.map((saver) => saver.flush())).finally(() => {
        for (const saver of last) saver.stop();
        release();
      });
    };
  }, [look, page]);

  /** The section with its newest text, which may be text that an earlier page could not send. */
  const open = useCallback(
    async (id: string): Promise<{ saver: Saver; returned?: string }> => {
      const known = savers.current.get(id);
      if (known) {
        known.sync();
        return { saver: known };
      }
      const section = await calls.read(id);
      const key = `${page}/${id}`;
      const found = (await look()).find((draft) => draft.section === id);
      const draft = found ? await takeOver(found, key, page).catch(() => null) : null;
      if (draft) look();
      const already = savers.current.get(id);
      if (already) return { saver: already };
      const saver = new Saver(
        section,
        () => calls.read(id),
        (text, version) => calls.write(id, text, version, leaving.current),
        {
          keep: (text) =>
            keep('drafts', {
              ...text,
              ...{ key, user, page, project, document, section: id },
              at: new Date().toISOString(),
            }),
          drop: () => drop('drafts', key),
        },
        draft ?? undefined,
      );
      savers.current.set(id, saver);
      let heading = `${section.heading}${section.level}`;
      saver.watch(() => {
        redraw((n) => n + 1);
        const { text } = saver;
        if (saver.dirty || heading === `${text.heading}${text.level}`) return;
        heading = `${text.heading}${text.level}`;
        store.invalidateQueries({ queryKey: documentKey(project, document), exact: true });
      });
      return { saver, returned: draft?.at };
    },
    [calls, document, look, page, project, store, user],
  );

  return useMemo(
    () => ({
      open,
      behind,
      look,
      get: (id: string) => savers.current.get(id),
      saveAll: async () =>
        (await Promise.all([...savers.current.values()].map((saver) => saver.flush()))).every(
          Boolean,
        ),
      syncAll: () => Promise.all([...savers.current.values()].map((saver) => saver.sync())),
      forget: async (id: string) => {
        await savers.current.get(id)?.forget();
        savers.current.delete(id);
      },
    }),
    [open, behind, look],
  );
}
export type Savers = ReturnType<typeof useSavers>;
