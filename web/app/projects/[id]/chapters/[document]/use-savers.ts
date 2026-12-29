'use client';

import { useQueryClient } from '@tanstack/react-query';
import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import {
  type Draft,
  drop,
  holdPage,
  keep,
  leftBehind,
  takeOver,
  whenOthersClose,
} from '@/lib/device-store';
import { type DocumentApi, documentKey } from '@/lib/documents';
import { Saver } from '@/lib/saver';

type Where = { user: string; project: string; document: string; calls: DocumentApi };

type Open = { saver: Saver; returned?: string };

/** Looks after the text of every section that was opened on this page, until all of it is sent. */
export function useSavers({ user, project, document, calls }: Where) {
  const store = useQueryClient();
  const savers = useRef(new Map<string, Saver>());
  const [page] = useState(() => crypto.randomUUID());
  const leaving = useRef(false);
  const [behind, setBehind] = useState<Draft[]>([]);
  const [closed, setClosed] = useState(0);
  const opening = useRef(new Map<string, Promise<unknown>>());
  const [, redraw] = useState(0);

  const look = useCallback(async () => {
    const drafts = await leftBehind(document, page).catch(() => []);
    setBehind(drafts);
    return drafts;
  }, [document, page]);

  useEffect(() => {
    const all = savers.current;
    const release = holdPage(page);
    const stop = new AbortController();
    look();
    whenOthersClose(document, page, () => setClosed((n) => n + 1), stop.signal).catch(() => {});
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
      stop.abort();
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
  }, [document, look, page]);

  /** The section with its newest text, which may be text that an earlier page could not send. */
  const openNow = useCallback(
    async (id: string): Promise<Open> => {
      const known = savers.current.get(id);
      const here = (draft: Draft) => draft.section === id;
      // Text that was typed here is never replaced by text from another page.
      if (known && (known.dirty || !(await look()).some(here) || known.dirty)) {
        known.sync();
        return { saver: known };
      }
      const section = await calls.read(id).catch((problem) => {
        if (known) return undefined; // What is open stays open, and the text waits on this device.
        throw problem;
      });
      if (!section) return { saver: known as Saver };
      if (known?.dirty) return { saver: known };
      // Its own place, so that words typed here at this very moment do not take it.
      const key = `${page}/${id}${known ? `/${crypto.randomUUID()}` : ''}`;
      const found = (await look()).find(here);
      const draft = found ? await takeOver(found, key, page).catch(() => null) : null;
      if (draft) look();
      if (known && (!draft || known.dirty)) return { saver: known };
      known?.stop();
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
  /** One after the other, so that two never share out the same text. */
  const open = useCallback(
    (id: string): Promise<Open> => {
      const before = opening.current.get(id) ?? Promise.resolve();
      const now = before.catch(() => {}).then(() => openNow(id));
      opening.current.set(id, now);
      return now;
    },
    [openNow],
  );

  return useMemo(
    () => ({
      open,
      /** Goes up when another page closed, because it may have left text here. */
      closed,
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
    [open, closed, behind, look],
  );
}
export type Savers = ReturnType<typeof useSavers>;
