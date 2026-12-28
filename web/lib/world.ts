import { useSyncExternalStore } from 'react';

/** The game world behind the pages. It is only ever scenery: every page works without it. */

export type Place = 'gate' | 'hangar' | 'control' | 'cockpit' | 'victory';
export type Battle = 'on' | 'paused' | 'hidden';

/** Raised when the pictures change, because a browser keeps each one for a year. */
export const EDITION = 1;
export const picture = (place: Place, name: 'still' | 'phone' | 'depth' | 'full') =>
  `/world/${place}-${name}.${EDITION}.${name === 'depth' ? 'webp' : 'avif'}`;

/** Which place a page belongs to. */
export function placeOf(path: string): Place {
  if (path === '/admin' || path.startsWith('/admin/')) return 'control';
  return path.startsWith('/projects/') && path !== '/projects/new' ? 'cockpit' : 'hangar';
}

const PLACE = 'brains-battle';
const watching = new Set<() => void>();
let chosen: Battle | undefined;

function now(): Battle {
  if (!chosen) {
    let kept: string | null = null;
    try {
      kept = localStorage.getItem(PLACE);
    } catch {
      // The browser keeps nothing. The choice then lasts for this visit.
    }
    chosen = kept === 'paused' || kept === 'hidden' ? kept : 'on';
  }
  return chosen;
}

export function setBattle(battle: Battle) {
  chosen = battle;
  try {
    localStorage.setItem(PLACE, battle);
  } catch {
    // As above.
  }
  for (const tell of watching) tell();
}

const watch = (tell: () => void) => {
  watching.add(tell);
  return () => watching.delete(tell);
};
export const useBattle = () => useSyncExternalStore(watch, now, (): Battle => 'on');

/** Whether this device should show the moving scene at all. If in doubt, the still picture. */
export function mayMove(world: 'full' | 'light' | 'still' | undefined): boolean {
  if (!world || world === 'still') return false; // Not known yet, or HQ switched it off.
  if (matchMedia('(prefers-reduced-motion: reduce)').matches) return false;
  const { connection, deviceMemory } = navigator as Navigator & {
    connection?: { saveData?: boolean; effectiveType?: string };
    deviceMemory?: number;
  };
  if (connection?.saveData || /2g$/.test(connection?.effectiveType ?? '')) return false;
  return (deviceMemory ?? 8) > 2;
}

/** Milliseconds for one frame. Slower than this, there is no need to watch for longer. */
export const HOPELESS = 150;

/** Picks the size of the drawing from how long the last frames took. Nothing left to give: stop. */
export function nextScale(scale: number, frame: number): number | undefined {
  if (frame <= 40) return scale;
  if (frame > HOPELESS) return undefined;
  return scale > 0.5 ? Math.max(0.5, scale * 0.75) : undefined;
}
