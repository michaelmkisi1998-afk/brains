'use client';

import { useCallback, useEffect, useState } from 'react';
import { Button } from '@/components/button';
import { Problems, useSend } from '@/components/form';
import { fieldApi, type Identity } from '@/lib/fieldwork';
import { showClock, words } from '@/lib/words';

const w = words.fieldwork.record;

/**
 * Who people are, for the records with these IDs. Each time it is asked for, the server writes it
 * down. It lives in this page's own state only: never in the memory for queries, the address, the
 * browser's storage or a log. It is gone as soon as the page shows something else.
 */
export function useNames(project: string, ids: string[]) {
  const key = ids.join(' ');
  const [open, setOpen] = useState<{ key: string; found: Record<string, Identity> }>();
  const hide = useCallback(() => setOpen(undefined), []);
  const form = useSend(
    () => ({}),
    async () => {
      const found: Record<string, Identity> = {};
      for (const id of ids) found[id] = await fieldApi(project).identity(id);
      setOpen({ key, found });
    },
  );
  // biome-ignore lint/correctness/useExhaustiveDependencies: other records, so other names.
  useEffect(() => hide, [key, hide]);
  useEffect(() => {
    // A browser may keep a whole page to go back to.
    window.addEventListener('pagehide', hide);
    return () => window.removeEventListener('pagehide', hide);
  }, [hide]);
  return { found: open?.key === key ? open.found : undefined, form, hide };
}
export type OpenNames = ReturnType<typeof useNames>;

/** Says first that opening the names is written down. */
export function NamesBox({
  names: { found, form, hide },
  body = w.namesBody,
  titles = {},
}: {
  names: OpenNames;
  body?: string;
  /** What each record is called, by its ID, if there are more than one. */
  titles?: Record<string, string>;
}) {
  const entries = Object.entries(found ?? {});
  const all = entries.map(([, one]) => one);
  const empty = all.every((one) => !one.answers.length && !one.media.length && !one.sent_text);
  const [link] = all.flatMap((one) => one.media);
  return (
    <section
      aria-labelledby="names"
      className="mt-10 max-w-3xl border-l-[3px] border-brass bg-panel p-4 sm:p-6"
    >
      <h2 id="names">{w.names}</h2>
      <Problems form={form} />
      <div role="status">
        {found && (
          <>
            <p className="mt-3">{empty ? w.namesNone : w.namesOn}</p>
            {link && <p>{w.namesFiles(showClock(link.expires_at))}</p>}
          </>
        )}
      </div>
      {!found && <p className="mt-3 max-w-prose">{body}</p>}
      <Button
        kind="quiet"
        className="mt-3"
        label={found ? w.namesHide : w.namesOpen}
        busy={form.busy}
        onClick={() => (found ? hide() : form.submit())}
      />
      {entries.map(
        ([id, one]) =>
          one.sent_text && (
            <details key={id} className="mt-3">
              <summary className="flex min-h-12 w-fit cursor-pointer items-center text-intel underline">
                {w.sent}
                {titles[id] && ` (${titles[id]})`}
              </summary>
              <pre className="wrap-anywhere whitespace-pre-wrap text-small">{one.sent_text}</pre>
            </details>
          ),
      )}
    </section>
  );
}
