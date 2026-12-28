'use client';

import { useEffect, useRef, useState } from 'react';
import { useNotices } from '@/lib/notices';
import type { Scene } from '@/lib/scene';
import { words } from '@/lib/words';
import { mayMove, type Place, picture, setBattle, useBattle } from '@/lib/world';

const w = words.world;

const LOOK: Record<
  Place,
  { focus: [number, number]; embers: number; beam: number; smoke: number }
> = {
  gate: { focus: [0.5, 0.5], embers: 0.9, beam: 0.35, smoke: 0.9 },
  hangar: { focus: [0.55, 0.5], embers: 0.12, beam: 0, smoke: 0.35 },
  control: { focus: [0.5, 0.5], embers: 0, beam: 0, smoke: 0.3 },
  cockpit: { focus: [0.5, 0.5], embers: 0.35, beam: 0.2, smoke: 0.6 },
  victory: { focus: [0.5, 0.55], embers: 0.7, beam: 0, smoke: 0.4 },
};
/** The battle waits this long after the last key. */
const TYPING = 2500;

/** The scene behind a page. The still comes first, and is all that a weak device ever loads. */
export function World({ place, fixed = true }: { place: Place; fixed?: boolean }) {
  const battle = useBattle();
  const { data } = useNotices(false);
  const canvas = useRef<HTMLCanvasElement>(null);
  const scene = useRef<Scene>(undefined);
  const [live, setLive] = useState(false);
  const world = data?.world;
  const wanted = battle === 'on';

  useEffect(() => {
    if (!wanted || !mayMove(world)) return;
    let gone = false;
    let made: Scene | undefined;
    const end = () => {
      gone = true;
      made?.stop();
      scene.current = undefined;
      setLive(false);
    };
    // Only when the page itself has nothing left to do.
    const idle = window.requestIdleCallback ?? ((run: () => void) => window.setTimeout(run, 600));
    const waiting = idle(async () => {
      const { startScene } = await import('@/lib/scene');
      if (gone || !canvas.current) return;
      const size = world === 'light' || window.innerWidth < 700 ? 'still' : 'full';
      const sources = { picture: picture(place, size), depth: picture(place, 'depth') };
      made = await startScene(canvas.current, sources, LOOK[place], end).catch(() => undefined);
      if (!made) return;
      if (gone) return made.stop();
      scene.current = made;
      made.run(!document.hidden);
      setLive(true);
    });
    return () => {
      (window.cancelIdleCallback ?? window.clearTimeout)(waiting);
      end();
    };
  }, [place, wanted, world]);

  useEffect(() => {
    let typing: ReturnType<typeof setTimeout> | undefined;
    const seen = () => scene.current?.run(!document.hidden && !typing);
    const key = () => {
      if (!typing) scene.current?.run(false);
      clearTimeout(typing);
      typing = setTimeout(() => {
        typing = undefined;
        seen();
      }, TYPING);
    };
    document.addEventListener('input', key);
    document.addEventListener('visibilitychange', seen);
    return () => {
      clearTimeout(typing);
      document.removeEventListener('input', key);
      document.removeEventListener('visibilitychange', seen);
    };
  }, []);

  if (battle === 'hidden') return null;
  const [x, y] = LOOK[place].focus;
  const at = { objectPosition: `${x * 100}% ${(1 - y) * 100}%` };
  return (
    <div
      aria-hidden="true"
      data-world={place}
      data-live={live}
      className={`pointer-events-none inset-0 -z-10 overflow-hidden bg-night ${fixed ? 'fixed' : 'absolute'}`}
    >
      <picture>
        <source media="(max-width: 699px)" srcSet={picture(place, 'phone')} />
        <img
          src={picture(place, 'still')}
          alt=""
          decoding="async"
          fetchPriority="low"
          className="absolute size-full object-cover"
          style={at}
          onError={(e) => {
            e.currentTarget.style.visibility = 'hidden';
          }}
        />
      </picture>
      <canvas
        key={`${place} ${wanted}`}
        ref={canvas}
        className={`absolute size-full transition-opacity duration-500 ${live ? 'opacity-100' : 'opacity-0'}`}
      />
    </div>
  );
}

const SMALL =
  'inline-flex min-h-12 cursor-pointer items-center px-2 text-small text-intel underline';

/** On every page with the world, and remembered. */
export function BattleControls() {
  const battle = useBattle();
  return (
    <>
      {battle !== 'hidden' && (
        <button
          type="button"
          className={SMALL}
          onClick={() => setBattle(battle === 'on' ? 'paused' : 'on')}
        >
          {battle === 'on' ? w.pause : w.go}
        </button>
      )}
      <button
        type="button"
        className={SMALL}
        onClick={() => setBattle(battle === 'hidden' ? 'on' : 'hidden')}
      >
        {battle === 'hidden' ? w.show : w.hide}
      </button>
    </>
  );
}
