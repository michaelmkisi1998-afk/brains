'use client';

import { type ReactNode, useCallback, useEffect, useRef, useState } from 'react';
import { mine } from '@/lib/device-store';
import { saveAll } from '@/lib/saver';
import { words } from '@/lib/words';
import { Button } from './button';

const w = words.leaving;

/** Before signing out: sends what was typed, and asks first if some of it cannot be sent. */
export function useLeaving(): { mayGo: () => Promise<boolean>; dialog: ReactNode } {
  const [answer, setAnswer] = useState<(go: boolean) => void>();
  const mayGo = useCallback(async () => {
    const sent = await saveAll();
    const left = await mine('drafts').catch(() => []);
    if (sent && !left.length) return true;
    return new Promise<boolean>((done) => setAnswer(() => done));
  }, []);
  const choose = (go: boolean) => {
    answer?.(go);
    setAnswer(undefined);
  };
  return { mayGo, dialog: answer && <Ask choose={choose} /> };
}

function Ask({ choose }: { choose: (go: boolean) => void }) {
  const box = useRef<HTMLDialogElement>(null);
  useEffect(() => box.current?.showModal(), []);
  return (
    <dialog
      ref={box}
      aria-labelledby="leaving"
      onCancel={() => choose(false)}
      className="m-auto w-full max-w-xl border-t-[3px] border-alert bg-panel p-6 text-bone backdrop:bg-night/80"
    >
      <h2 id="leaving">{w.title}</h2>
      <p className="my-4">{w.body}</p>
      <div className="flex flex-wrap gap-2">
        <Button label={w.stay} onClick={() => choose(false)} />
        <Button label={w.go} kind="quiet" onClick={() => choose(true)} />
      </div>
    </dialog>
  );
}
