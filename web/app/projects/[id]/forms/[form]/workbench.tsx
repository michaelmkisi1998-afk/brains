'use client';

import { useEffect, useRef } from 'react';
import { Button } from '@/components/button';
import { move, remove } from '@/lib/form-change';
import { findItem, usesOf } from '@/lib/form-model';
import { words } from '@/lib/words';
import { type Bench, WHOLE } from './bench';
import { FormSettings } from './form-settings';
import { titleOf } from './line-up';
import { QuestionEditor } from './question-editor';
import { SectionEditor } from './section-editor';

const w = words.forms;

/** The one part that is chosen: the whole form, a section or a question. */
export function Workbench(bench: Bench) {
  const { model, chosen, tools, change, choose, findings, offerUndo } = bench;
  const place = findItem(model, chosen);
  const at = model.sections.findIndex((one) => one.id === chosen);
  const section = model.sections[at];
  const head = useRef<HTMLHeadingElement>(null);
  const before = useRef(chosen);
  useEffect(() => {
    if (before.current !== chosen) head.current?.focus();
    before.current = chosen;
  }, [chosen]);

  const about = findings.filter((one) =>
    place
      ? one.key === place.item.key
      : section
        ? one.section === at + 1
        : !one.key && !one.section && !one.component_id,
  );
  const shift = (step: 1 | -1) => change((now) => move(now, chosen, step));
  function takeAway() {
    const name = titleOf(model, chosen);
    const uses = place ? usesOf(model, place.item.key) : 0;
    const says = section ? w.sectionRemoved(name, section.questions.length) : w.removed(name, uses);
    change((now) => remove(now, chosen));
    choose(WHOLE);
    offerUndo(says);
  }
  return (
    <div className="bg-panel p-4 sm:p-6">
      <h3
        ref={head}
        tabIndex={-1}
        className="mb-3 line-clamp-3 font-label text-label font-semibold outline-none"
      >
        {chosen === WHOLE ? w.settingsTitle : titleOf(model, chosen)}
      </h3>
      {tools && chosen !== WHOLE && (
        <div className="mb-4 flex flex-wrap gap-2">
          <Button kind="quiet" label={w.up} onClick={() => shift(-1)} />
          <Button kind="quiet" label={w.down} onClick={() => shift(1)} />
          <Button kind="quiet" label={w.remove} onClick={takeAway} />
        </div>
      )}
      {about.length > 0 && (
        <ul className="mb-5 border-l-[3px] border-brass pl-3">
          {about.map((one) => (
            <li key={`${one.code}${one.text}`}>
              <span aria-hidden="true" className={one.stops ? 'text-alert' : 'text-brass'}>
                {one.stops ? '▲ ' : '■ '}
              </span>
              <span className="text-small text-dust">{one.stops ? w.problems : w.advice}: </span>
              {one.text}
            </li>
          ))}
        </ul>
      )}
      {place ? (
        <QuestionEditor key={chosen} {...bench} place={place} />
      ) : section ? (
        <SectionEditor key={chosen} {...bench} section={section} />
      ) : (
        <FormSettings {...bench} />
      )}
    </div>
  );
}
