'use client';

import {
  ClipboardCheck,
  ClipboardList,
  FileOutput,
  type LucideIcon,
  Map as MapIcon,
  PenLine,
} from 'lucide-react';
import Link from 'next/link';
import { usePathname, useSearchParams } from 'next/navigation';
import { type Area, areaPath, TABS, tabOf, whereIn } from '@/lib/areas';
import { words } from '@/lib/words';
import { TwoLines } from './button';

const w = words.areas;

function useHere() {
  const query = useSearchParams();
  const here = whereIn(usePathname());
  if (!here) return undefined;
  const document = here.document ?? query.get('document');
  return { ...here, to: (area: Area) => areaPath(here.project, area, document) };
}
const current = (yes: boolean) => (yes ? 'page' : undefined);

/** The areas of one project: the tabs, and under them the pages of the open tab. */
export function ProjectNav({ width }: { width: string }) {
  const here = useHere();
  if (!here) return null;
  const tab = tabOf(here.area);
  return (
    <div className="border-b border-raised bg-panel">
      <nav aria-label={w.tabs} className={`mx-auto grid grid-cols-5 px-4 max-sm:hidden ${width}`}>
        {TABS.map(([first]) => (
          <Link
            key={first}
            href={here.to(first)}
            aria-current={current(first === tab[0])}
            className="flex min-h-12 flex-col border-b-[3px] border-transparent px-3 py-1.5 text-bone no-underline hover:bg-raised aria-[current]:border-brass aria-[current]:bg-raised"
          >
            <TwoLines of={[w.names[first][0], w.names[first][1]]} />
          </Link>
        ))}
      </nav>
      {tab.length > 1 && (
        <nav
          aria-label={w.inside(w.names[tab[0]][0])}
          className={`mx-auto flex flex-wrap gap-x-2 wrap-normal border-raised px-4 sm:border-t ${width}`}
        >
          {tab.map((area) => (
            <Link
              key={area}
              href={here.to(area)}
              aria-current={current(area === here.area)}
              className="flex min-h-11 flex-col justify-center border-b-[3px] border-transparent px-2 text-bone no-underline hover:bg-raised aria-[current]:border-brass max-sm:flex-1 max-sm:items-center sm:min-h-12 sm:flex-row sm:items-baseline sm:gap-x-2 sm:px-3 sm:py-3"
            >
              <span className="text-small sm:hidden">
                <span className="sr-only">{w.names[area][0]}, </span>
                {w.names[area][2]}
              </span>
              <span className="hidden font-label text-label font-semibold uppercase sm:inline">
                {w.names[area][0]}
                <span className="sr-only">, </span>
              </span>
              <span className="hidden text-small text-dust sm:inline">{w.names[area][1]}</span>
            </Link>
          ))}
        </nav>
      )}
    </div>
  );
}

const ICON: Partial<Record<Area, LucideIcon>> = {
  briefing: MapIcon,
  dossier: PenLine,
  recon: ClipboardCheck,
  loadout: ClipboardList,
  extraction: FileOutput,
};

/** The same tabs at the bottom of a phone, with an icon and the plain word. */
export function BottomBar() {
  const here = useHere();
  if (!here) return null;
  const tab = tabOf(here.area);
  return (
    <nav
      aria-label={w.tabs}
      className="stuck z-10 flex flex-wrap wrap-normal border-t border-line bg-panel sm:hidden"
    >
      {TABS.map(([first]) => {
        const Icon = ICON[first];
        return (
          <Link
            key={first}
            href={here.to(first)}
            aria-current={current(first === tab[0])}
            className="flex min-h-14 flex-1 flex-col items-center justify-center border-t-[3px] border-transparent px-1 py-1 text-center text-small text-bone no-underline aria-[current]:border-brass aria-[current]:bg-raised"
          >
            {Icon && <Icon aria-hidden="true" className="size-5" />}
            <span>
              <span className="sr-only">{w.names[first][0]}, </span>
              {w.names[first][2]}
            </span>
          </Link>
        );
      })}
    </nav>
  );
}
