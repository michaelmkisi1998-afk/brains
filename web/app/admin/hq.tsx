'use client';

import Link from 'next/link';
import { usePathname } from 'next/navigation';
import { type ReactNode, useEffect, useState } from 'react';
import { TwoLines } from '@/components/button';
import { Door } from '@/components/door';
import { Frame } from '@/components/frame';
import { Missing } from '@/components/states';
import { words } from '@/lib/words';

const w = words.hq;

/** The door of HQ. The server checks every request again, so this only keeps the pages tidy. */
export function Hq({ children }: { children: ReactNode }) {
  return (
    <Frame wide>
      {(me) =>
        !me.is_admin ? (
          <Missing label={words.errors.home} />
        ) : !me.hq_open ? (
          <Door />
        ) : (
          <div className="grid gap-x-8 gap-y-4 lg:grid-cols-[15rem_minmax(0,1fr)]">
            <Menu />
            <div className="min-w-0">{children}</div>
          </div>
        )
      }
    </Frame>
  );
}

const WIDE = '(min-width: 64rem)';
const isWide = () => window.matchMedia(WIDE).matches;

function Menu() {
  const here = usePathname();
  // On a phone the page comes first, so the menu starts folded and folds again after a choice.
  const [open, setOpen] = useState(isWide);
  useEffect(() => {
    const size = window.matchMedia(WIDE);
    const fit = () => setOpen(size.matches);
    size.addEventListener('change', fit);
    return () => size.removeEventListener('change', fit);
  }, []);
  const parts = Object.entries(w.parts);
  const current = parts.findLast(([to]) => here === to || here.startsWith(`${to}/`));
  return (
    <nav aria-label={w.menu}>
      <details open={open} onToggle={(e) => setOpen(e.currentTarget.open)} className="group">
        <summary className="flex min-h-12 cursor-pointer items-center gap-2 lg:hidden">
          <span aria-hidden="true" className="group-open:rotate-90">
            ▸
          </span>
          {w.menu}
        </summary>
        <ul>
          {parts.map(([to, label]) => (
            <li key={to}>
              <Link
                href={to}
                aria-current={to === current?.[0] ? 'page' : undefined}
                onClick={() => setOpen(isWide())}
                className="flex min-h-12 flex-col border-l-[3px] border-transparent px-3 py-1.5 text-bone no-underline hover:bg-panel aria-[current]:border-brass aria-[current]:bg-raised"
              >
                <TwoLines of={label} />
              </Link>
            </li>
          ))}
        </ul>
      </details>
    </nav>
  );
}
