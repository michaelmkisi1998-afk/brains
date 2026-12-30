'use client';

import { useMemo, useState } from 'react';
import { Button } from '@/components/button';
import { Blocks } from '@/components/paper';
import { blocksIn, type Change, nowIn } from '@/lib/solutions';
import { compare, folds, type Mark, type Side } from '@/lib/word-diff';
import { words } from '@/lib/words';

const w = words.solution;
const SIDES = ['before', 'after'] as const;

/** Before and after on white paper: beside each other, or one at a time on a small screen. */
export function Changes({
  project,
  changes,
  looking,
}: {
  project: string;
  changes: Change[];
  looking: boolean;
}) {
  const [seen, setSeen] = useState<(typeof SIDES)[number]>('after');
  const [whole, setWhole] = useState(false);
  const pairs = useMemo(
    () => changes.map((one) => compare(blocksIn(one.before), blocksIn(nowIn(one)))),
    [changes],
  );
  const hides = pairs.some((pair) =>
    SIDES.some((side) => folds(pair[side].near).some((fold) => fold.hidden)),
  );
  return (
    <div className="mt-4">
      <p className="mb-3 text-small text-dust">
        <del>{w.key.sample}</del> {w.key.gone} ·{' '}
        <ins className="decoration-double">{w.key.sample}</ins> {w.key.new}
      </p>
      <div className="mb-3 flex flex-wrap gap-2">
        {/* biome-ignore lint/a11y/useSemanticElements: two buttons need no border and legend. */}
        <div role="group" aria-label={w.line} className="flex flex-wrap gap-2 lg:hidden">
          {SIDES.map((side) => (
            <button
              key={side}
              type="button"
              aria-pressed={seen === side}
              onClick={() => setSeen(side)}
              className="min-h-12 cursor-pointer border border-line px-4 font-label text-label font-semibold hover:bg-raised aria-pressed:border-brass aria-pressed:bg-raised"
            >
              {w[side]}
            </button>
          ))}
        </div>
        {hides && (
          <Button
            kind="quiet"
            label={whole ? w.part : w.whole}
            aria-pressed={whole}
            onClick={() => setWhole(!whole)}
          />
        )}
      </div>
      {changes.map((change, n) => (
        <section key={change.id} aria-label={change.name || w.nameless} className="mb-6">
          <h3 className="mb-2 font-semibold">{change.name || words.paper.noHeading}</h3>
          <div className="grid items-start gap-4 lg:grid-cols-2">
            {SIDES.map((side) => (
              <div key={side} className={seen === side ? 'min-w-0' : 'min-w-0 max-lg:hidden'}>
                <h4 className="mb-1 font-label text-label font-semibold uppercase">{w[side]}</h4>
                <section aria-label={`${w[side]}: ${change.name || w.nameless}`} className="paper">
                  <Paper
                    side={(pairs[n] as (typeof pairs)[number])[side]}
                    mark={side === 'before' ? 'gone' : 'new'}
                    project={project}
                    whole={whole}
                  />
                </section>
                {side === 'after' && change.edited_after && (
                  <p className="mt-1 text-small text-dust">{looking ? w.editedThere : w.edited}</p>
                )}
              </div>
            ))}
          </div>
        </section>
      ))}
    </div>
  );
}

function Paper({
  side,
  mark,
  project,
  whole,
}: {
  side: Side;
  mark: Mark;
  project: string;
  whole: boolean;
}) {
  if (!side.blocks.length) return <p className="note">{w.empty}</p>;
  return folds(side.near).map((fold) =>
    fold.hidden && !whole ? (
      <p key={fold.from} className="note fold">
        {w.skipped(fold.to - fold.from)}
      </p>
    ) : (
      <Blocks
        key={fold.from}
        blocks={side.blocks.slice(fold.from, fold.to)}
        project={project}
        differs={(block) => side.whole.has(block)}
        note={w.note[mark]}
      />
    ),
  );
}
