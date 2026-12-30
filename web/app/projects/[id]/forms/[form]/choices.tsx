'use client';

import { useEffect, useRef, useState } from 'react';
import { Button } from '@/components/button';
import { Field } from '@/components/form';
import { addOptions, MOST, moveOption, setOptionLabel, setOptionValue } from '@/lib/form-change';
import { editItem, type Item, type Option } from '@/lib/form-model';
import { inWords } from '@/lib/form-words';
import { words } from '@/lib/words';
import type { Bench } from './bench';
import { Piece, WordsFields } from './words-fields';

const w = words.forms;

export function Choices({ model, change, tools, item }: Bench & { item: Item }) {
  const { id } = item;
  const options = item.options ?? [];
  const language = model.languages[0] ?? 'en';
  const box = useRef<HTMLDivElement>(null);
  const [added, setAdded] = useState<string>();
  useEffect(() => {
    if (added) box.current?.querySelector<HTMLElement>(`#option-${added}-${language}`)?.focus();
  }, [added, language]);
  const nameOf = (one: Option, n: number) => inWords(one.label, language) || w.option(n + 1);
  function add(after: string | undefined, labels: string[]) {
    let last: string | undefined;
    change((now) => {
      const [next, made] = addOptions(now, id, after, labels);
      last = made;
      return made ? next : now;
    });
    setAdded(last);
  }
  const drop = (option: string) =>
    change((now) =>
      editItem(now, id, (one) => ({
        ...one,
        options: one.options?.filter((o) => o.id !== option),
      })),
    );
  return (
    <Piece of={w.options} id="choices">
      {tools && <p className="mb-3 text-small text-dust">{w.optionsHint}</p>}
      <div ref={box}>
        <ol>
          {options.map((one, n) => (
            <li
              key={one.id}
              className="mb-3 border-b border-raised pb-1"
              onKeyDown={(event) => {
                const typing = event.target instanceof HTMLInputElement;
                if (!tools || event.key !== 'Enter' || !typing || event.nativeEvent.isComposing)
                  return;
                event.preventDefault();
                add(one.id, ['']);
              }}
              onPaste={(event) => {
                const lines = event.clipboardData
                  .getData('text')
                  .split(/\r?\n/)
                  .map((line) => line.trim())
                  .filter(Boolean);
                if (!tools || lines.length < 2) return;
                event.preventDefault();
                const blank = !inWords(one.label, language);
                add(one.id, lines);
                if (blank) drop(one.id);
              }}
            >
              <WordsFields
                id={`option-${one.id}`}
                label={w.option(n + 1)}
                languages={model.languages}
                most={500}
                value={one.label}
                put={(lang, text) =>
                  change(
                    (now) => setOptionLabel(now, id, one.id, lang, text),
                    `option-${one.id}-${lang}`,
                  )
                }
              />
              {tools && (
                <div className="-mt-2 mb-2 flex flex-wrap gap-2">
                  {n > 0 && (
                    <Small
                      label={w.up}
                      name={w.optionUp(nameOf(one, n))}
                      act={() => change((now) => moveOption(now, id, one.id, -1))}
                    />
                  )}
                  {n < options.length - 1 && (
                    <Small
                      label={w.down}
                      name={w.optionDown(nameOf(one, n))}
                      act={() => change((now) => moveOption(now, id, one.id, 1))}
                    />
                  )}
                  <Small
                    label={w.remove}
                    name={w.optionRemove(nameOf(one, n))}
                    act={() => drop(one.id)}
                  />
                </div>
              )}
            </li>
          ))}
        </ol>
      </div>
      {tools && options.length < MOST.options && (
        <Button kind="quiet" label={w.addOption} onClick={() => add(undefined, [''])} />
      )}
      {tools && options.length > 0 && (
        <details className="mt-3">
          <summary className="flex min-h-12 w-fit cursor-pointer items-center text-intel underline">
            {w.optionValues}
          </summary>
          {options.map((one, n) => (
            <OptionValue
              key={one.id}
              option={one}
              name={nameOf(one, n)}
              others={options.filter((o) => o !== one).map((o) => o.value)}
              put={(value) =>
                change((now) => setOptionValue(now, id, one.id, value), `value-${one.id}`)
              }
            />
          ))}
        </details>
      )}
    </Piece>
  );
}

const Small = ({ label, name, act }: { label: string; name: string; act: () => void }) => (
  <button
    type="button"
    aria-label={name}
    onClick={act}
    className="min-h-11 cursor-pointer px-2 text-small text-intel underline"
  >
    {label}
  </button>
);

function OptionValue({
  option,
  name,
  others,
  put,
}: {
  option: Option;
  name: string;
  others: string[];
  put: (value: string) => void;
}) {
  const [typed, setTyped] = useState(option.value);
  const [seen, setSeen] = useState(option.value);
  if (seen !== option.value) {
    setSeen(option.value);
    setTyped(option.value);
  }
  const fits = (value: string) => !!value.trim() && !others.includes(value);
  return (
    <Field
      id={`value-${option.id}`}
      label={w.optionValue(name)}
      maxLength={100}
      autoComplete="off"
      value={typed}
      onChange={(e) => {
        const value = e.target.value;
        setTyped(value);
        if (!fits(value)) return;
        setSeen(value);
        put(value);
      }}
      error={fits(typed) ? undefined : w.valueWrong}
    />
  );
}
