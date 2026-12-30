'use client';

import { type ReactNode, useCallback, useEffect, useRef, useState } from 'react';

/** What was just done. It takes the focus, because the button that did it may be gone. */
export function useSaid() {
  const [said, setSaid] = useState<{ text: string; more?: ReactNode; bad?: boolean }>();
  const box = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (said?.text) box.current?.focus();
  }, [said]);
  const say = useCallback(
    (text: string, how: { more?: ReactNode; bad?: boolean } = {}) => setSaid({ text, ...how }),
    [],
  );
  const shown = (
    <div
      ref={box}
      tabIndex={-1}
      role={said?.bad ? 'alert' : 'status'}
      className={
        said?.text
          ? `mb-4 flex flex-wrap items-center gap-4 border-l-[3px] bg-panel p-3 outline-none ${said.bad ? 'border-alert' : 'border-clear'}`
          : 'sr-only'
      }
    >
      {said?.text}
      {said?.more}
    </div>
  );
  return { say, shown };
}
export type Say = ReturnType<typeof useSaid>['say'];
