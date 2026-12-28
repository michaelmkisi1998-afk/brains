'use client';

import { ChevronLeft, ChevronRight, Pause, Play } from 'lucide-react';
import { type ReactNode, useEffect, useState } from 'react';
import { keepTips, keptTips, useNotices } from '@/lib/notices';
import { words } from '@/lib/words';

const w = words.tips;
const EACH = 8000;

/**
 * One short tip at a time. It can be read by everyone but is never announced on its own.
 * While something loads, only the tips that are already here are used.
 */
export function Tips({ ask = true }: { ask?: boolean }) {
  const { data } = useNotices(ask);
  const [tips, setTips] = useState<string[]>([]);
  const [at, setAt] = useState(0);
  const [still, setStill] = useState(false);
  useEffect(() => {
    const now = data?.tips.map((tip) => tip.text_en);
    if (now) keepTips(now);
    const list = now ?? keptTips();
    setTips(list);
    setAt(Math.floor(Math.random() * list.length));
  }, [data]);
  useEffect(() => {
    if (window.matchMedia('(prefers-reduced-motion: reduce)').matches) setStill(true);
  }, []);
  const many = tips.length;
  // biome-ignore lint/correctness/useExhaustiveDependencies: each tip gets its full time, also after a button.
  useEffect(() => {
    if (still || many < 2) return;
    const next = setTimeout(() => setAt((n) => (n + 1) % many), EACH);
    return () => clearTimeout(next);
  }, [still, many, at]);
  const tip = tips[at];
  if (!tip) return null;
  return (
    <aside aria-label={w.title} className="flex flex-wrap items-center gap-x-4 bg-panel px-4 py-2">
      <p key={at} className="fade min-w-0 flex-1 basis-60">
        <span className="font-label text-label font-semibold text-brass uppercase">{w.tip} </span>
        {tip}
      </p>
      {many > 1 && (
        <div className="-mx-3 flex flex-wrap">
          <Small name={w.previous} go={() => setAt((at + many - 1) % many)}>
            <ChevronLeft aria-hidden="true" />
          </Small>
          <Small name={still ? w.go : w.pause} go={() => setStill(!still)}>
            {still ? <Play aria-hidden="true" /> : <Pause aria-hidden="true" />}
          </Small>
          <Small name={w.next} go={() => setAt((at + 1) % many)}>
            <ChevronRight aria-hidden="true" />
          </Small>
        </div>
      )}
    </aside>
  );
}

function Small({ name, go, children }: { name: string; go: () => void; children: ReactNode }) {
  return (
    <button
      type="button"
      aria-label={name}
      onClick={go}
      className="grid size-12 cursor-pointer place-items-center text-dust hover:bg-raised hover:text-bone"
    >
      {children}
    </button>
  );
}
