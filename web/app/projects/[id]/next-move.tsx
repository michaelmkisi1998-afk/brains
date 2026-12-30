'use client';

import Link from 'next/link';
import { useState } from 'react';
import { linkLook, Titled, TwoLines } from '@/components/button';
import type { Move } from '@/lib/next-move';
import { words } from '@/lib/words';

const w = words.research.next;

/** Remembers for this visit which suggestion was put away, so that another one can still come. */
export function useHidden(project: string) {
  const place = `brains-next-${project}`;
  const [hidden, setHidden] = useState(() => {
    try {
      return sessionStorage.getItem(place);
    } catch {
      return null;
    }
  });
  return {
    hidden,
    hide: (move: Move) => {
      setHidden(move.says);
      try {
        sessionStorage.setItem(place, move.says);
      } catch {
        // It comes back with the next page, and nothing is lost.
      }
    },
  };
}

/** One suggestion with its reason. */
export function NextMove({ move, hide }: { move: Move; hide: () => void }) {
  return (
    <section
      aria-labelledby="next"
      className="mt-8 border-l-[3px] border-brass bg-panel p-4 sm:p-6"
    >
      <h2 id="next">
        <Titled of={w.title} />
      </h2>
      <p className="my-3 max-w-prose">{move.says}</p>
      <div className="flex flex-wrap items-center gap-3">
        <Link href={move.to} className={linkLook()}>
          <TwoLines of={w.moves[move.kind].go} />
        </Link>
        <button
          type="button"
          onClick={hide}
          className="min-h-12 cursor-pointer px-2 text-intel underline"
        >
          {w.hide}
        </button>
      </div>
    </section>
  );
}
