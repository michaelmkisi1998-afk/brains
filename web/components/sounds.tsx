'use client';

import { useEffect } from 'react';
import { changeSound, listen, play, useSound, wake } from '@/lib/sound';
import { words } from '@/lib/words';

const w = words.sound;

export function Sounds() {
  useEffect(() => listen(document), []);
  return null;
}

/** Turns every sound on or off with one click. */
export function Speaker({ className = '' }: { className?: string }) {
  const { on } = useSound();
  return (
    <button
      type="button"
      role="switch"
      aria-checked={on}
      aria-label={w.name}
      data-sound="none"
      onClick={() => {
        changeSound({ on: !on });
        wake();
        play('click');
      }}
      className={`flex min-h-12 cursor-pointer flex-col px-3 py-1 text-left hover:bg-raised ${className}`}
    >
      <span className="font-label text-label font-semibold uppercase">{w.name}</span>
      <span className="text-small">{on ? w.on : w.off}</span>
    </button>
  );
}

export function Volume() {
  const { on, volume } = useSound();
  return (
    <>
      <Speaker className="-ml-3" />
      <label htmlFor="volume" className="mt-2 block font-semibold">
        {w.volume}
      </label>
      <input
        id="volume"
        type="range"
        min={0}
        max={100}
        step={5}
        value={Math.round(volume * 100)}
        disabled={!on}
        onChange={(e) => changeSound({ volume: Number(e.target.value) / 100 })}
        onPointerUp={() => play('click')}
        className="h-12 w-full max-w-sm accent-brass disabled:opacity-60"
      />
    </>
  );
}
