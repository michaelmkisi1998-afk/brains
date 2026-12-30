'use client';

import { Volume2, VolumeX } from 'lucide-react';
import { useEffect } from 'react';
import { changeSound, listen, play, useSound, wake } from '@/lib/sound';
import { words } from '@/lib/words';

const w = words.sound;

export function Sounds() {
  useEffect(() => listen(document), []);
  return null;
}

/** Turns every sound on or off with one click. */
export function Speaker({
  className = '',
  small = false,
}: {
  className?: string;
  /** On a phone an icon tells whether it is on, with the word under it. */
  small?: boolean;
}) {
  const { on } = useSound();
  const Icon = on ? Volume2 : VolumeX;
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
      className={`flex min-h-12 cursor-pointer flex-col py-1 text-left hover:bg-raised ${small ? 'px-1 sm:px-3' : 'px-3'} ${className}`}
    >
      {small && (
        <span className="flex flex-col items-center sm:hidden">
          <Icon aria-hidden="true" className="size-5" />
          <span className="text-small">{w.name}</span>
        </span>
      )}
      <span className={small ? 'hidden sm:contents' : 'contents'}>
        <span className="font-label text-label font-semibold uppercase">{w.name}</span>
        <span className="text-small">{on ? w.on : w.off}</span>
      </span>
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
