'use client';

import { Fragment, type ReactNode, useState } from 'react';
import {
  gapsOf,
  inOrder,
  isDated,
  lanesOf,
  namesOf,
  type Part,
  type Station,
  type Study,
  short,
} from '@/lib/research';
import { words } from '@/lib/words';

const w = words.research;
type View = 'map' | 'list';

/** On a small screen the list is easier to read, so it comes first there. */
const first = (): View => (window.matchMedia('(min-width: 64rem)').matches ? 'map' : 'list');

/**
 * The study as a map or as a list, with the same facts in both. The map is only a picture, so a
 * screen reader always gets the list.
 */
export function OperationMap({ study, list }: { study: Study; list?: ReactNode }) {
  const [view, setView] = useState<View>(first);
  return (
    <>
      <fieldset className="mb-4">
        <legend className="sr-only">{w.map.show}</legend>
        <div className="flex flex-wrap gap-2">
          {(['map', 'list'] as const).map((one) => (
            <label
              key={one}
              className="flex min-h-12 cursor-pointer items-center gap-2 border border-line px-4 hover:bg-raised has-checked:border-brass has-checked:bg-raised has-focus-visible:outline-3 has-focus-visible:outline-offset-2 has-focus-visible:outline-brass"
            >
              <input
                type="radio"
                name="map-view"
                className="size-4 shrink-0 accent-brass"
                checked={view === one}
                onChange={() => setView(one)}
              />
              {w.map.views[one]}
            </label>
          ))}
        </div>
      </fieldset>
      {view === 'map' ? (
        <>
          <MapPicture study={study} />
          <div className="sr-only">
            <PlainList study={study} />
          </div>
          {list && <p className="mt-3 text-dust">{w.plan.change}</p>}
        </>
      ) : (
        (list ?? <PlainList study={study} />)
      )}
    </>
  );
}

/** What a part depends on, in words: "Answers: Specific objective 1". */
export function linksOf(study: Study, part: Part, names: Map<string, string>) {
  return study.links
    .filter((link) => link.from_id === part.id)
    .map((link) => ({
      link,
      text: `${w.relations[link.relation]}: ${names.get(link.to_id) ?? ''}`,
      // The link of a guessed part is part of that guess, and is not said twice.
      guessed: link.status === 'suggested' && !!link.id,
    }));
}

function PlainList({ study }: { study: Study }) {
  const parts = inOrder(study.components);
  const names = namesOf(parts);
  return (
    <ul className="border-t border-raised">
      {parts.map((part) => {
        const links = linksOf(study, part, names).map((one) => one.text);
        return (
          <li key={part.id} className="border-b border-raised py-3">
            <p className="font-semibold">{names.get(part.id)}</p>
            <p className="max-w-prose">{short(part.content)}</p>
            {links.length > 0 && <p className="text-small text-dust">{links.join(' · ')}</p>}
            <Signs study={study} part={part} names={names} />
          </li>
        );
      })}
    </ul>
  );
}

/** What there is to know about a part besides its text. The same words on the map and the list. */
export function Signs({
  study,
  part,
  names,
}: {
  study: Study;
  part: Part;
  names: Map<string, string>;
}) {
  const gaps = gapsOf(study, part.id);
  const guessed = linksOf(study, part, names).filter((one) => one.guessed);
  return (
    <>
      {part.status === 'suggested' && (
        <p className="text-small text-intel">
          <span aria-hidden="true">◇ </span>
          {w.plan.suggestedShort}
        </p>
      )}
      {guessed.map(({ text }) => (
        <p key={text} className="text-small text-intel">
          <span aria-hidden="true">◇ </span>
          {text}. {w.plan.suggestedShort}
        </p>
      ))}
      {isDated(study, part.id) && (
        <p className="text-small text-brass">
          <span aria-hidden="true">↻ </span>
          {w.dated.tag}
        </p>
      )}
      {gaps.map((gap) => (
        <p key={gap.kind} className="text-small text-alert">
          <span aria-hidden="true">○ </span>
          {w.gaps.kinds[gap.kind]}
        </p>
      ))}
    </>
  );
}

const GRID = {
  backgroundImage:
    'linear-gradient(to right, rgb(113 128 128 / 0.13) 1px, transparent 1px), linear-gradient(to bottom, rgb(113 128 128 / 0.13) 1px, transparent 1px)',
  backgroundSize: '2rem 2rem',
};

function MapPicture({ study }: { study: Study }) {
  const { lanes, apart } = lanesOf(study);
  const names = namesOf(inOrder(study.components));
  return (
    <div aria-hidden="true" className="border border-raised bg-panel p-4 sm:p-6" style={GRID}>
      <p className="mb-6 flex flex-wrap gap-x-6 gap-y-1 text-small text-dust">
        <span className="flex items-center gap-2">
          <span className="w-10 border-t-2 border-brass" />
          {w.map.key.solid}
        </span>
        <span className="flex items-center gap-2">
          <span className="w-10 border-t-2 border-dashed border-alert" />
          {w.map.key.broken}
        </span>
      </p>
      {lanes.map(({ objective, stations }) => (
        <ol key={objective.id} className="mb-8 flex flex-col md:flex-row">
          <Stop next={stations[0]}>
            <Spot study={study} part={objective} names={names} />
          </Stop>
          {stations.map((station, n) => (
            <Stop
              // biome-ignore lint/suspicious/noArrayIndexKey: one stop for each kind, in order.
              key={n}
              empty={!station.parts.length}
              next={stations[n + 1]}
            >
              {station.parts.length
                ? station.parts.map((part) => (
                    <Spot key={part.id} study={study} part={part} names={names} />
                  ))
                : w.map.noStation[station.kind as keyof typeof w.map.noStation]}
            </Stop>
          ))}
        </ol>
      ))}
      {apart.length > 0 && (
        <>
          <p className="mb-3 font-label text-label font-semibold">{w.map.apart}</p>
          <ul className="grid gap-x-6 gap-y-4 md:grid-cols-3">
            {apart.map((part) => {
              const links = linksOf(study, part, names).map((one) => one.text);
              return (
                <li key={part.id} className="min-w-0 border-l-2 border-line pl-3">
                  <Spot study={study} part={part} names={names} />
                  {links.length > 0 && <p className="text-small text-dust">{links.join(' · ')}</p>}
                </li>
              );
            })}
          </ul>
        </>
      )}
    </div>
  );
}

/** A stop on the way, with the line to the next one: down on a phone, across on a wide screen. */
function Stop({
  next,
  empty = false,
  children,
}: {
  next?: Station;
  empty?: boolean;
  children: ReactNode;
}) {
  const line = next?.linked ? 'border-solid border-brass' : 'border-dashed border-alert';
  return (
    <li className="flex min-w-0 gap-3 max-md:pb-1 md:flex-1 md:flex-col md:gap-2">
      <span className="flex shrink-0 items-center gap-1 max-md:flex-col">
        <span
          className={`size-4 shrink-0 rounded-full border-2 ${empty ? 'border-alert' : 'border-brass bg-brass'}`}
        />
        {next && (
          <Fragment>
            <span className={`hidden flex-1 border-t-2 md:block ${line}`} />
            <span className={`min-h-6 flex-1 border-l-2 md:hidden ${line}`} />
          </Fragment>
        )}
      </span>
      <span className={`block min-w-0 pb-4 md:pr-4 ${empty ? 'text-alert' : ''}`}>{children}</span>
    </li>
  );
}

function Spot({ study, part, names }: { study: Study; part: Part; names: Map<string, string> }) {
  return (
    <div className="mb-3 bg-panel/90">
      <p className="font-label text-label font-semibold">{names.get(part.id)}</p>
      <p className="text-small">{short(part.content)}</p>
      <Signs study={study} part={part} names={names} />
    </div>
  );
}
