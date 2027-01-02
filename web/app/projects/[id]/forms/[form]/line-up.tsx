'use client';

import { type KeyboardEvent, useEffect, useRef, useState } from 'react';
import { Button } from '@/components/button';
import { Choice } from '@/components/form';
import { addItem, addPart, MOST, move } from '@/lib/form-change';
import { everyItem, findItem, type Item, type Model } from '@/lib/form-model';
import { inWords } from '@/lib/form-words';
import type { QuestionType } from '@/lib/forms';
import { inOrder, namesOf } from '@/lib/research';
import { words } from '@/lib/words';
import { type Bench, WHOLE } from './bench';

const w = words.forms;

/** What the list calls a question or a section. */
export function titleOf(model: Model, id: string): string {
  const language = model.languages[0] ?? 'en';
  const item = findItem(model, id)?.item;
  if (item) return inWords(item.label, language) || w.noWords;
  const at = model.sections.findIndex((one) => one.id === id);
  return inWords(model.sections[at]?.title, language) || w.section(at + 1);
}

const ROW =
  'block min-h-12 w-full cursor-pointer border-l-[3px] border-transparent py-2 pr-2 text-left hover:bg-panel aria-[current]:border-brass aria-[current]:bg-raised';

/** Every section with its questions. Choosing one opens it on the workbench. */
export function LineUp(bench: Bench) {
  const { model, chosen, choose, tools, change, findings, parts } = bench;
  const list = useRef<HTMLElement>(null);
  // After a move into another section the button is a new one, so it gets the focus again.
  const [follow, setFollow] = useState<{ id: string; says: string }>();
  useEffect(() => {
    if (follow) list.current?.querySelector<HTMLElement>(`[data-id="${follow.id}"]`)?.focus();
  }, [follow]);
  const names = namesOf(inOrder(parts));
  const problems = new Set(findings.flatMap((one) => (one.stops && one.key ? one.key : [])));
  const badSections = new Set(findings.flatMap((one) => (one.stops && one.section) || []));

  const keys = (id: string) => (event: KeyboardEvent) => {
    const step = event.key === 'ArrowUp' ? -1 : event.key === 'ArrowDown' ? 1 : undefined;
    if (!tools || !event.altKey || !step) return;
    event.preventDefault();
    change((now) => move(now, id, step));
    setFollow({ id, says: w.moved(titleOf(model, id)) });
  };
  const row = (id: string) => ({
    type: 'button' as const,
    'data-id': id,
    'aria-current': id === chosen ? ('true' as const) : undefined,
    onClick: () => choose(id),
    onKeyDown: keys(id),
    className: ROW,
  });
  let number = 0;
  const line = (item: Item, place: string) => {
    const marks = [
      w.types[item.type],
      item.relevance && w.marks.conditional,
      item.identifier && w.marks.identifier,
      ...item.serves.flatMap((id) => names.get(id) ?? []),
    ];
    return (
      <li key={item.id}>
        <button
          {...row(item.id)}
          style={{ paddingInlineStart: place.includes('.') ? '1.75rem' : '0.75rem' }}
        >
          <span className="line-clamp-2">
            {place}. {titleOf(model, item.id)}
          </span>
          <span className="block text-small text-dust">{marks.filter(Boolean).join(' · ')}</span>
          {problems.has(item.key) && <Problem />}
        </button>
        {item.questions && item.questions.length > 0 && (
          <ol>{item.questions.map((child, n) => line(child, `${place}.${n + 1}`))}</ol>
        )}
      </li>
    );
  };
  return (
    <>
      <nav
        ref={list}
        aria-label={w.areas.list[1]}
        aria-describedby={tools ? 'move-keys' : undefined}
        className="border-y border-raised @5xl:max-h-[60dvh] @5xl:overflow-y-auto"
      >
        <button {...row(WHOLE)} style={{ paddingInlineStart: '0.75rem' }}>
          <span className="font-label text-label font-semibold uppercase">{w.settings[0]}</span>
          <span className="sr-only">,</span>{' '}
          <span className="block text-small text-dust">{w.settings[1]}</span>
        </button>
        <ol>
          {model.sections.map((section, n) => (
            <li key={section.id} className="border-t border-raised">
              <button {...row(section.id)} style={{ paddingInlineStart: '0.75rem' }}>
                <span className="font-semibold">{titleOf(model, section.id)}</span>
                <span className="block text-small text-dust">
                  {[w.section(n + 1), section.relevance && w.marks.conditional]
                    .filter(Boolean)
                    .join(' · ')}
                </span>
                {badSections.has(n + 1) && <Problem />}
              </button>
              {section.questions.length ? (
                <ol>
                  {section.questions.map((item) => {
                    number += 1;
                    return line(item, String(number));
                  })}
                </ol>
              ) : (
                <p className="px-3 pb-2 text-small text-dust">{w.noQuestions}</p>
              )}
            </li>
          ))}
        </ol>
      </nav>
      <p role="status" className="sr-only">
        {follow?.says}
      </p>
      {!model.sections.length && <p className="mt-3">{w.empty}</p>}
      {tools && (
        <>
          <p id="move-keys" className="mt-2 text-small text-dust @max-5xl:hidden">
            {w.keys}
          </p>
          <Add {...bench} />
        </>
      )}
    </>
  );
}

const Problem = () => (
  <span className="block text-small text-alert">
    <span aria-hidden="true">▲ </span>
    {w.marks.problem}
  </span>
);

const TYPES = w.types;
function Add({ model, chosen, choose, change, say }: Bench) {
  const [type, setType] = useState<QuestionType>('short_text');
  const last = model.sections[model.sections.length - 1];
  const where = chosen === WHOLE ? last?.id : chosen;
  const roomFor = where && everyItem(model).length < MOST.questions;
  const inside =
    where &&
    (model.sections.some((one) => one.id === where) ||
      findItem(model, where)?.item.type === 'repeat_group');
  const add = (make: (now: Model) => [Model, string]) => {
    say('');
    let made = '';
    change((now) => {
      const [next, id] = make(now);
      made = id;
      return next;
    });
    choose(made);
  };
  return (
    <div className="mt-4 bg-panel p-3">
      {roomFor && (
        <Choice
          id="new-type"
          label={<span className="font-semibold">{w.addType}</span>}
          hint={(inside ? w.addIn : w.addAfter)(titleOf(model, where))}
          options={TYPES}
          value={type}
          onChange={(e) => setType(e.target.value as QuestionType)}
        />
      )}
      <div className="flex flex-wrap gap-2">
        {roomFor && (
          <Button
            kind="quiet"
            label={w.add}
            onClick={() => add((now) => addItem(now, where, type))}
          />
        )}
        {model.sections.length < MOST.sections ? (
          <Button kind="quiet" label={w.addSection} onClick={() => add((now) => addPart(now))} />
        ) : (
          <p>{w.full}</p>
        )}
      </div>
    </div>
  );
}
