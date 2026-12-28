'use client';

import { type ReactNode, useEffect, useMemo, useRef, useState } from 'react';
import { Button } from '@/components/button';
import { Blocks } from '@/components/paper';
import { Refusal } from '@/lib/api';
import { print, type Text } from '@/lib/blocks';
import { words } from '@/lib/words';

const w = words.editor.clash;

/** Two texts for one section. Nothing is replaced until the person has seen both and chosen. */
export function Clash({
  project,
  mine,
  theirs,
  keep,
  take,
}: {
  project: string;
  mine: Text;
  theirs: Text;
  keep: () => Promise<void>;
  take: () => void;
}) {
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState<string>();
  const title = useRef<HTMLHeadingElement>(null);
  useEffect(() => title.current?.focus(), []);
  async function keepMine() {
    setBusy(true);
    setProblem(undefined);
    try {
      await keep();
    } catch (error) {
      if (!(error instanceof Refusal)) throw error;
      setProblem(`${error.title} ${error.detail}`);
    }
    setBusy(false);
  }
  return (
    <section aria-labelledby="clash">
      <div role="alert" className="border-l-[3px] border-brass bg-panel p-4">
        <h2 id="clash" ref={title} tabIndex={-1} className="outline-none">
          {w.title}
        </h2>
        <p>{w.body}</p>
        <p>{w.safe}</p>
        {problem && <p className="mt-2 text-alert">{problem}</p>}
      </div>
      <div className="mt-4 grid gap-4 md:grid-cols-2">
        <Side title={w.mine} project={project} text={mine} other={theirs}>
          <Button label={w.keep} kind="quiet" busy={busy} onClick={keepMine} />
        </Side>
        <Side title={w.theirs} project={project} text={theirs} other={mine}>
          <Button label={w.take} kind="quiet" busy={busy} onClick={take} />
        </Side>
      </div>
    </section>
  );
}

function Side({
  title,
  project,
  text,
  other,
  children,
}: {
  title: string;
  project: string;
  text: Text;
  other: Text;
  children: ReactNode;
}) {
  const there = useMemo(() => new Set(other.blocks.map(print)), [other]);
  return (
    <section aria-label={title} className="flex min-w-0 flex-col">
      <h3 className="font-label text-label font-semibold">{title}</h3>
      <div className="my-2">{children}</div>
      <div className="paper">
        <h2>{text.heading || words.paper.noHeading}</h2>
        <Blocks blocks={text.blocks} project={project} differs={(b) => !there.has(print(b))} />
      </div>
    </section>
  );
}
