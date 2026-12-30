'use client';

import { useQueryClient } from '@tanstack/react-query';
import { useCallback, useEffect, useState } from 'react';
import { Refusal } from '@/lib/api';
import { type Draft, drop, holdPage, keep, leftBehind, takeOver } from '@/lib/device-store';
import {
  type DraftGot,
  draftOf,
  type FormText,
  formsApi,
  formsKey,
  type Instrument,
  sameForm,
} from '@/lib/forms';
import { Saver } from '@/lib/saver';
import { words } from '@/lib/words';

export type FormSaver = Saver<DraftGot, FormText>;
/** A large form takes seconds to save, so this waits longer than the chapter editor. */
const PAUSE = 2000;
const WAYS = { of: (got: DraftGot) => got.text, same: sameForm, pause: PAUSE };

/** The number stands in the name, because a copy of version 1 is not the draft of version 2. */
const nameOf = (number: number) => `form-${number}`;

export type OpenForm = {
  /** Another one each time that the form is opened again. */
  page: string;
  shown: Instrument;
  /** Only for a draft that can change. */
  saver?: FormSaver;
  /** When the changes were made that an earlier page could not send. */
  returned?: string;
  /** There are such changes, but no draft to put them in. */
  waiting?: boolean;
};

/** Opens one form, with what an earlier page could not send, and looks after it until it is saved. */
export function useForm({
  user,
  project,
  form,
  reads,
}: {
  user: string;
  project: string;
  form: string;
  /** Only look: nothing is kept or sent. */
  reads: boolean;
}) {
  const store = useQueryClient();
  const [open, setOpen] = useState<OpenForm>();
  const [error, setError] = useState<unknown>();
  const [turn, setTurn] = useState(0);
  const again = useCallback(() => setTurn((n) => n + 1), []);

  // biome-ignore lint/correctness/useExhaustiveDependencies: each turn opens the form again.
  useEffect(() => {
    const calls = formsApi(project);
    const page = crypto.randomUUID();
    const release = holdPage(page);
    let saver: FormSaver | undefined;
    let over = false;
    let leaving = false;

    async function start(shown: Instrument): Promise<OpenForm> {
      const got = draftOf(shown);
      if (reads || shown.archived_at) return { page, shown };
      const [left] = await leftBehind(form, page).catch(() => []);
      if (!got || !shown.draft) return { page, shown, waiting: !!left };
      const key = `${page}/${form}`;
      const section = nameOf(shown.draft.number);
      const taken = left && (await takeOver(left, key, page).catch(() => null));
      let draft = taken as unknown as Draft<FormText> | null | undefined;
      // Made for a version that is published now. Version 0 never fits, so the two are compared.
      if (draft && draft.section !== section) draft = { ...draft, version: 0 };
      const read = async () => {
        const now = draftOf(await calls.show(form));
        if (!now) throw new Refusal('no_draft', 409, words.errors.title, words.forms.waiting, '');
        return now;
      };
      saver = new Saver<DraftGot, FormText>(
        got,
        read,
        async (text, version) => {
          const saved = draftOf(await calls.save(form, text, version, leaving));
          return saved ?? (await read());
        },
        {
          keep: (text) => {
            const kept: Draft<FormText> = {
              ...text,
              ...{ key, user, page, project, document: form, section },
              at: new Date().toISOString(),
            };
            return keep('drafts', kept as unknown as Draft);
          },
          drop: () => drop('drafts', key),
        },
        draft ?? undefined,
        WAYS,
      );
      return { page, shown, saver, returned: draft?.at };
    }

    calls
      .show(form)
      .then(start)
      .then(
        (now) => {
          if (over) return saver?.stop();
          setError(undefined);
          setOpen(now);
        },
        (problem) => over || setError(problem),
      );

    const send = () => saver?.flush();
    const seen = () => {
      leaving = document.visibilityState === 'hidden';
      if (leaving) send();
      else saver?.sync();
    };
    const closing = (event: BeforeUnloadEvent) => {
      if (saver?.dirty) event.preventDefault();
    };
    document.addEventListener('visibilitychange', seen);
    window.addEventListener('focus', seen);
    window.addEventListener('online', send);
    window.addEventListener('beforeunload', closing);
    return () => {
      over = true;
      document.removeEventListener('visibilitychange', seen);
      window.removeEventListener('focus', seen);
      window.removeEventListener('online', send);
      window.removeEventListener('beforeunload', closing);
      // What cannot be sent now stays on this device, and the next page finds it.
      Promise.resolve(send()).finally(() => {
        saver?.stop();
        release();
        store.invalidateQueries({ queryKey: formsKey(project) });
      });
    };
  }, [user, project, form, reads, turn, store]);

  return { open, error, again };
}
