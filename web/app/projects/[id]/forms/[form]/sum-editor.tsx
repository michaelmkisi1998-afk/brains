'use client';

import { Button } from '@/components/button';
import { Choice } from '@/components/form';
import {
  changeSumKind,
  fromSimpleSum,
  type SimpleSum,
  type SumKind,
  type Term,
  toSimpleSum,
} from '@/lib/form-logic';
import { findKey, type Item, type Model } from '@/lib/form-model';
import { inWords, sumInWords } from '@/lib/form-words';
import type { Sum } from '@/lib/forms';
import { words } from '@/lib/words';
import { NumberField } from './limit-fields';
import { Piece, Tick } from './words-fields';

const w = words.forms;
const s = w.sum;
const NUMBERS = ['integer', 'decimal', 'rating', 'calculated'];
const FIXED = '#';
const TODAY = '#today';

/** How a result is worked out, in plain words. */
export function SumEditor({
  model,
  sum,
  from,
  put,
}: {
  model: Model;
  sum: Sum | undefined;
  from: Item[];
  put: (sum: Sum | undefined, tag?: string) => void;
}) {
  const language = model.languages[0] ?? 'en';
  const simple = sum && toSimpleSum(sum);
  const send = (next: SimpleSum, tag?: string) => put(fromSimpleSum(next), tag);
  const says = sum && sumInWords(sum, (key) => findKey(model, key), language);
  return (
    <Piece of={s.title} id="sum">
      {sum && !simple ? (
        <>
          <p className="mb-2 border-l-[3px] border-line pl-3">{says}</p>
          <p className="mb-3 text-small text-dust">{s.deep}</p>
          <Button kind="quiet" label={w.rule.replace} onClick={() => put(undefined)} />
        </>
      ) : (
        <Choice
          id="sum-kind"
          label={<span className="font-semibold">{s.kind}</span>}
          empty={simple ? undefined : s.choose}
          options={s.kinds}
          value={simple?.kind ?? ''}
          onChange={(e) => send(changeSumKind(simple, e.target.value as SumKind))}
        />
      )}
      {simple && <Terms sum={simple} from={from} language={language} send={send} />}
      {simple && (
        <>
          <p className="mb-1 border-l-[3px] border-line pl-3">{says}</p>
          <p className="text-small text-dust">{s.missing}</p>
        </>
      )}
    </Piece>
  );
}

function Terms({
  sum,
  from,
  language,
  send,
}: {
  sum: SimpleSum;
  from: Item[];
  language: string;
  send: (sum: SimpleSum, tag?: string) => void;
}) {
  const { kind, terms, places } = sum;
  const labels = s.terms[kind];
  const list = kind === 'add' || kind === 'multiply';
  const set = (n: number, term: Term, tag?: string) =>
    send({ ...sum, terms: terms.toSpliced(n, 1, term) }, tag);
  const group = from.find((one) => terms[0] && 'answer' in terms[0] && one.key === terms[0].answer);
  /** The questions that fit in this place. */
  const fits = (n: number): Item[] => {
    if (kind === 'years') return from.filter((one) => one.type === 'date');
    if (kind === 'sum_of' && n === 1)
      return (group?.questions ?? []).filter((one) => NUMBERS.includes(one.type));
    if (kind === 'count_of' || kind === 'sum_of')
      return from.filter((one) => one.type === 'repeat_group');
    return from.filter((one) => NUMBERS.includes(one.type));
  };
  const numbers = list || kind === 'subtract' || kind === 'divide';
  const rows = kind === 'years' && sum.today ? [terms[0], undefined] : terms;
  return (
    <>
      {rows.map((term, n) => {
        const label = labels?.[n] ?? s.term(n + 1);
        const answer = term && 'answer' in term ? term.answer : '';
        const known = fits(n);
        const options = {
          ...(kind === 'years' && n === 1 ? { [TODAY]: s.today } : {}),
          ...(answer && !known.some((one) => one.key === answer)
            ? { [answer]: w.rule.lost(answer) }
            : {}),
          ...Object.fromEntries(
            known.map((one) => [one.key, inWords(one.label, language) || one.key]),
          ),
          ...(numbers ? { [FIXED]: s.fixed } : {}),
        };
        return (
          // biome-ignore lint/suspicious/noArrayIndexKey: a number has no name but its place.
          <div key={n}>
            <Choice
              id={`sum-term-${n}`}
              label={label}
              hint={known.length || numbers ? undefined : s.none}
              empty={w.rule.choose}
              options={options}
              value={!term ? TODAY : 'number' in term ? FIXED : answer}
              onChange={(e) => {
                const next = e.target.value;
                if (kind === 'years' && n === 1) {
                  const [first = { answer: '' }] = terms;
                  const today = next === TODAY;
                  return send({
                    ...sum,
                    today,
                    terms: today ? [first] : [first, { answer: next }],
                  });
                }
                set(n, next === FIXED ? { number: 1 } : { answer: next });
              }}
            />
            {term && 'number' in term && (
              <NumberField
                id={`sum-number-${n}`}
                label={s.fixedOf(label)}
                value={term.number}
                put={(number) => number !== undefined && set(n, { number }, `sum-number-${n}`)}
              />
            )}
            {list && terms.length > 2 && (
              <button
                type="button"
                onClick={() => send({ ...sum, terms: terms.toSpliced(n, 1) })}
                className="-mt-2 mb-2 min-h-11 cursor-pointer text-small text-intel underline"
              >
                {s.drop(n + 1)}
              </button>
            )}
          </div>
        );
      })}
      {list && terms.length < 50 && (
        <Button
          kind="quiet"
          className="mb-3"
          label={s.more}
          onClick={() => send({ ...sum, terms: [...terms, { answer: '' }] })}
        />
      )}
      {kind === 'divide' && (
        <Tick
          id="percent"
          label={s.percent}
          checked={!!sum.percent}
          onChange={(percent) => send({ ...sum, percent })}
        />
      )}
      {kind !== 'years' && kind !== 'count_of' && (
        <Tick
          id="round"
          label={s.round}
          checked={places !== undefined}
          onChange={(yes) => send({ ...sum, places: yes ? 1 : undefined })}
        />
      )}
      {places !== undefined && (
        <Choice
          id="places"
          label={s.places}
          options={Object.fromEntries([0, 1, 2, 3, 4, 5, 6].map((n) => [n, String(n)]))}
          value={places}
          onChange={(e) => send({ ...sum, places: Number(e.target.value) })}
        />
      )}
    </>
  );
}
