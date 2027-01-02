'use client';

import { Button } from '@/components/button';
import { Choice, Field } from '@/components/form';
import { fromSimple, howsFor, needsValue, type SimpleRule, toSimple } from '@/lib/form-logic';
import { findKey, type Item, type Model } from '@/lib/form-model';
import { howWords, inWords, ruleInWords } from '@/lib/form-words';
import type { How, Leaf, Rule } from '@/lib/forms';
import { words } from '@/lib/words';
import { NumberField } from './limit-fields';
import { Piece } from './words-fields';

const w = words.forms;
const r = w.rule;

/** When a question or a section is asked, in plain words. `from` is what stands before it. */
export function RuleEditor({
  model,
  rule,
  from,
  put,
}: {
  model: Model;
  rule: Rule | undefined;
  from: Item[];
  put: (rule: Rule | undefined, tag?: string) => void;
}) {
  const language = model.languages[0] ?? 'en';
  const simple = rule && toSimple(rule);
  const blank = (): Leaf => ({ question: '', is: 'answered' });
  const send = (next: SimpleRule, tag?: string) => put(fromSimple(next), tag);
  const line = (n: number, next: Leaf, tag?: string) =>
    simple && send({ ...simple, lines: simple.lines.toSpliced(n, 1, next) }, tag);
  if (!rule) {
    return (
      <Piece of={r.title} id="rule">
        <p className="mb-3">{r.always}</p>
        {from.length ? (
          <Button
            kind="quiet"
            label={r.add}
            onClick={() => send({ not: false, join: 'all', lines: [blank()] })}
          />
        ) : (
          <p className="text-small text-dust">{r.none}</p>
        )}
      </Piece>
    );
  }
  const says = ruleInWords(rule, (key) => findKey(model, key), language);
  return (
    <Piece of={r.title} id="rule">
      {simple ? (
        <>
          <Choice
            id="rule-way"
            label={<span className="sr-only">{r.way}</span>}
            options={{ only: r.only, never: r.never }}
            value={simple.not ? 'never' : 'only'}
            onChange={(e) => send({ ...simple, not: e.target.value === 'never' })}
          />
          {simple.lines.length > 1 && (
            <Choice
              id="rule-join"
              label={<span className="font-semibold">{r.join}</span>}
              options={r.joins}
              value={simple.join}
              onChange={(e) => send({ ...simple, join: e.target.value as SimpleRule['join'] })}
            />
          )}
          <ol>
            {simple.lines.map((leaf, n) => (
              // biome-ignore lint/suspicious/noArrayIndexKey: a condition has no name but its place.
              <li key={n} className="mb-3 border-b border-raised">
                <Line
                  n={n + 1}
                  leaf={leaf}
                  from={from}
                  language={language}
                  put={(next, tag) => line(n, next, tag && `${tag}-${n}`)}
                />
                {simple.lines.length > 1 && (
                  <button
                    type="button"
                    onClick={() => send({ ...simple, lines: simple.lines.toSpliced(n, 1) })}
                    className="-mt-2 mb-2 min-h-11 cursor-pointer text-small text-intel underline"
                  >
                    {r.drop(n + 1)}
                  </button>
                )}
              </li>
            ))}
          </ol>
        </>
      ) : (
        <>
          <p className="mb-2 border-l-[3px] border-line pl-3">{says}</p>
          <p className="mb-3 text-small text-dust">{r.deep}</p>
        </>
      )}
      <div className="flex flex-wrap gap-2">
        {simple && simple.lines.length < 50 && (
          <Button
            kind="quiet"
            label={r.more}
            onClick={() => send({ ...simple, lines: [...simple.lines, blank()] })}
          />
        )}
        {!simple && (
          <Button
            kind="quiet"
            label={r.replace}
            onClick={() => send({ not: false, join: 'all', lines: [blank()] })}
          />
        )}
        <Button kind="quiet" label={r.clear} onClick={() => put(undefined)} />
      </div>
    </Piece>
  );
}

function Line({
  n,
  leaf,
  from,
  language,
  put,
}: {
  n: number;
  leaf: Leaf;
  from: Item[];
  language: string;
  put: (leaf: Leaf, tag?: string) => void;
}) {
  const target = from.find((one) => one.key === leaf.question);
  const hows = howsFor(target);
  const options = Object.fromEntries([
    ['', r.choose],
    ...(leaf.question && !target ? [[leaf.question, r.lost(leaf.question)]] : []),
    ...from.map((one) => [one.key, inWords(one.label, language) || one.key]),
  ]);
  function pick(key: string) {
    const next = from.find((one) => one.key === key);
    const how = howsFor(next).includes('equals') ? 'equals' : (howsFor(next).at(-1) ?? 'answered');
    // "is" or "includes" is what people want most. For the others only "is answered" makes sense.
    put({ question: key, is: how === 'not_answered' ? 'answered' : how });
  }
  return (
    <>
      <Choice
        id={`rule-question-${n}`}
        label={r.question(n)}
        options={options}
        value={leaf.question}
        onChange={(e) => pick(e.target.value)}
      />
      {leaf.question && (
        <Choice
          id={`rule-how-${n}`}
          label={r.how(n)}
          options={Object.fromEntries(
            [...new Set([...hows, leaf.is])].map((how) => [how, howWords(how, target?.type)]),
          )}
          value={leaf.is}
          onChange={(e) => {
            const is = e.target.value as How;
            put(needsValue(is) ? { ...leaf, is } : { question: leaf.question, is });
          }}
        />
      )}
      {target?.identifier && <p className="mb-3 text-small text-dust">{r.identifying}</p>}
      {leaf.question && needsValue(leaf.is) && (
        <Value n={n} leaf={leaf} target={target} language={language} put={put} />
      )}
    </>
  );
}

function Value({
  n,
  leaf,
  target,
  language,
  put,
}: {
  n: number;
  leaf: Leaf;
  target: Item | undefined;
  language: string;
  put: (leaf: Leaf, tag?: string) => void;
}) {
  const id = `rule-value-${n}`;
  const { value } = leaf;
  const send = (next: Leaf['value'], tag?: string) => {
    const { value: _, ...rest } = leaf;
    put(next === undefined || next === '' ? rest : { ...rest, value: next }, tag);
  };
  const type = target?.type;
  if (type === 'yes_no' || type === 'consent') {
    const [yes, no] = type === 'consent' ? r.agreed : r.yesNo;
    return (
      <Choice
        id={id}
        label={r.value(n)}
        empty={r.chooseValue}
        options={{ yes, no }}
        value={typeof value === 'boolean' ? (value ? 'yes' : 'no') : ''}
        onChange={(e) => send(e.target.value ? e.target.value === 'yes' : undefined)}
      />
    );
  }
  if (type === 'single_select' || type === 'multiple_select') {
    const options = (target?.options ?? []).map((one): [string, string] => [
      one.value,
      inWords(one.label, language) || one.value,
    ]);
    if (typeof value === 'string' && !options.some(([one]) => one === value))
      options.push([value, value]);
    return (
      <Choice
        id={id}
        label={r.value(n)}
        empty={r.chooseValue}
        options={Object.fromEntries(options)}
        value={typeof value === 'string' ? value : ''}
        onChange={(e) => send(e.target.value)}
      />
    );
  }
  if (type && ['integer', 'decimal', 'rating', 'calculated'].includes(type)) {
    return (
      <NumberField
        id={id}
        label={r.value(n)}
        whole={type === 'integer' || type === 'rating'}
        value={typeof value === 'number' ? value : undefined}
        put={(next) => send(next, id)}
      />
    );
  }
  return (
    <Field
      id={id}
      label={r.value(n)}
      type={type === 'date' || type === 'time' ? type : 'text'}
      maxLength={500}
      autoComplete="off"
      value={value === undefined || value === null ? '' : String(value)}
      onChange={(e) => send(e.target.value, id)}
    />
  );
}
