'use client';

import { useEffect, useRef, useState } from 'react';
import { Button } from '@/components/button';
import { Area } from '@/components/form';
import { NeedsAi } from '@/components/needs-ai';
import { words } from '@/lib/words';

const w = words.solution;
const EQUAL = 'max-sm:flex-1 max-sm:px-2';

/** The three answers. None is chosen in advance, so Enter alone never approves anything. */
export function Decide({
  again,
  busy,
  approve,
  adjust,
  reject,
}: {
  /** False where no other one can be prepared from here. */
  again: boolean;
  busy: boolean;
  approve: () => void;
  adjust: () => void;
  reject: (reason: string, another: boolean) => void;
}) {
  const [asking, setAsking] = useState(false);
  const [reason, setReason] = useState('');
  const box = useRef<HTMLElement>(null);
  useEffect(() => {
    if (asking) box.current?.querySelector('textarea')?.focus();
  }, [asking]);
  if (asking) {
    const turnDown = (another: boolean) => () => reject(reason.trim(), another);
    return (
      <section ref={box} aria-label={w.decision} className="mt-6 max-w-2xl bg-panel p-4">
        <Area
          id="reason"
          label={`${w.reject.title} (${words.optional})`}
          hint={again ? w.reject.hint : undefined}
          maxLength={1000}
          value={reason}
          onChange={(e) => setReason(e.target.value)}
        />
        <div className="flex flex-wrap items-start gap-2">
          {again && (
            <NeedsAi>
              <Button label={w.reject.another} busy={busy} onClick={turnDown(true)} />
            </NeedsAi>
          )}
          <Button label={w.reject.only} kind="quiet" busy={busy} onClick={turnDown(false)} />
          <Button label={w.reject.back} kind="quiet" onClick={() => setAsking(false)} />
        </div>
      </section>
    );
  }
  return (
    <section
      data-decide=""
      aria-label={w.decision}
      className="z-10 mt-6 flex flex-wrap gap-2 wrap-normal bg-panel p-3 [--stuck:3.5rem] max-sm:-mx-4 max-sm:[@media(min-height:40rem)]:stuck"
    >
      <Button label={w.green} busy={busy} onClick={approve} className={EQUAL} />
      <Button label={w.adjust} kind="quiet" onClick={adjust} className={EQUAL} />
      <Button label={w.negative} kind="quiet" onClick={() => setAsking(true)} className={EQUAL} />
    </section>
  );
}
