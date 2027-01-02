'use client';

import { useState } from 'react';
import { Button } from '@/components/button';
import { Choice, Field } from '@/components/form';
import { changeType, FAMILY, isChoosing, losesPieces, moveTo } from '@/lib/form-change';
import {
  before,
  editItem,
  everyItem,
  type findItem,
  type Item,
  KEY,
  putWords,
  rename,
  setLabel,
} from '@/lib/form-model';
import type { QuestionType } from '@/lib/forms';
import { words } from '@/lib/words';
import type { Bench } from './bench';
import { Choices } from './choices';
import { LimitFields } from './limit-fields';
import { titleOf } from './line-up';
import { RuleEditor } from './rule-editor';
import { ServesFields } from './serves-fields';
import { SumEditor } from './sum-editor';
import { Tick, WordsFields } from './words-fields';

const w = words.forms;
export type Place = NonNullable<ReturnType<typeof findItem>>;

export function QuestionEditor({ place, ...bench }: Bench & { place: Place }) {
  const { model, change, tools, findings, offerUndo } = bench;
  const { item } = place;
  const { id, type, key } = item;
  const edit = (next: Partial<Item>, tag?: string) =>
    change((now) => editItem(now, id, (one) => ({ ...one, ...next })), tag);

  function retype(to: QuestionType) {
    const lost = losesPieces(item, to);
    change((now) => changeType(now, id, to));
    const says = (['options', 'questions', 'calculation'] as const)
      .filter((one) => lost[one])
      .map((one) => w.putAside[one]);
    if (!says.length) return;
    offerUndo([...says, w.putAside.back].join(' '));
  }
  const suspicious = findings.some((one) => one.key === key && one.code === 'looks_identifying');
  const mayIdentify = type !== 'consent' && type !== 'repeat_group';
  return (
    <>
      {tools && (
        <Choice
          id="question-type"
          label={<span className="font-semibold">{w.type}</span>}
          hint={w.typeHints[type]}
          options={typesFor(place)}
          value={type}
          onChange={(e) => retype(e.target.value as QuestionType)}
        />
      )}
      <WordsFields
        id="question-label"
        label={w.labelOf[type] ?? w.label}
        languages={model.languages}
        most={2000}
        long
        value={item.label}
        put={(language, text) =>
          change((now) => setLabel(now, id, language, text), `label-${id}-${language}`)
        }
      />
      <WordsFields
        id="question-hint"
        label={w.hint}
        hint={w.hintHint}
        languages={model.languages}
        most={2000}
        optional
        value={item.hint}
        put={(language, text) =>
          change(
            (now) =>
              editItem(now, id, (one) => ({ ...one, hint: putWords(one.hint, language, text) })),
            `hint-${id}-${language}`,
          )
        }
      />
      {isChoosing(type) && <Choices {...bench} item={item} />}
      {tools && (
        <>
          {type === 'calculated' && (
            <SumEditor
              model={model}
              sum={item.calculation ?? undefined}
              from={before(model, id)}
              put={(calculation, tag) => edit({ calculation }, tag && `${tag}-${id}`)}
            />
          )}
          {type !== 'calculated' && (
            <Tick
              id="required"
              label={w.required}
              checked={!!item.required}
              onChange={(required) => edit({ required })}
            />
          )}
          {mayIdentify && (
            <>
              <Tick
                id="identifier"
                label={w.identifier}
                hint={w.identifierHint}
                checked={!!item.identifier}
                onChange={(identifier) => edit({ identifier })}
              />
              {suspicious && !item.identifier && (
                <div className="mb-4 border-l-[3px] border-brass bg-raised p-3">
                  <p className="mb-2">{w.looksIdentifying}</p>
                  <Button kind="quiet" label={w.mark} onClick={() => edit({ identifier: true })} />
                </div>
              )}
            </>
          )}
          {FAMILY[type] && <LimitFields item={item} edit={edit} />}
          <RuleEditor
            model={model}
            rule={item.relevance ?? undefined}
            from={before(model, id)}
            put={(relevance, tag) => edit({ relevance }, tag && `${tag}-${id}`)}
          />
          <ServesFields {...bench} item={item} edit={edit} />
          <More {...bench} place={place} />
        </>
      )}
    </>
  );
}

/** A repeat group cannot stand inside another one, so there it is not offered. */
function typesFor({ group }: Place): Record<string, string> {
  if (!group) return w.types;
  const { repeat_group: _, ...rest } = w.types;
  return rest;
}

function More({
  model,
  change,
  published,
  place: { item, section, group },
}: Bench & { place: Place }) {
  const { id, key } = item;
  const [typed, setTyped] = useState(key);
  // The short name follows the words of a new question, and Undo changes it too.
  const [seen, setSeen] = useState(key);
  if (seen !== key) {
    setSeen(key);
    setTyped(key);
  }
  const taken = everyItem(model).some((one) => one.item.id !== id && one.item.key === typed);
  const wrong = !KEY.test(typed) ? w.keyWrong : taken ? w.keyTaken : undefined;
  const places = Object.fromEntries(
    model.sections.flatMap((one) => [
      [one.id, titleOf(model, one.id)],
      ...(item.type === 'repeat_group' ? [] : one.questions)
        .filter((q) => q.type === 'repeat_group')
        .map((q) => [q.id, w.inGroup(titleOf(model, q.id))]),
    ]),
  );
  return (
    <details className="mt-6 border-t border-line pt-2">
      <summary className="flex min-h-12 w-fit cursor-pointer items-center text-intel underline">
        {w.more}
      </summary>
      <Field
        id="question-key"
        label={w.key}
        hint={published && !item.fresh ? `${w.keyHint} ${w.keyPublished}` : w.keyHint}
        maxLength={32}
        autoComplete="off"
        autoCapitalize="none"
        spellCheck={false}
        value={typed}
        onChange={(e) => {
          const next = e.target.value;
          setTyped(next);
          const free = !everyItem(model).some((one) => one.item.id !== id && one.item.key === next);
          if (!KEY.test(next) || !free) return;
          setSeen(next);
          change(
            (now) => editItem(rename(now, id, next), id, (one) => ({ ...one, fresh: false })),
            `key-${id}`,
          );
        }}
        error={wrong}
      />
      <Choice
        id="question-place"
        label={<span className="font-semibold">{w.place}</span>}
        options={places}
        value={group?.id ?? section.id}
        onChange={(e) => {
          const where = e.target.value;
          change((now) => moveTo(now, id, where));
        }}
      />
    </details>
  );
}
