'use client';

import { useEffect, useRef, useState } from 'react';
import { Button, Titled } from '@/components/button';
import { Area, Choice, type Errors, Field, Problems, useSend } from '@/components/form';
import {
  type Asked,
  type Calculation,
  firstAnswers,
  moreFields,
  plansApi,
  SIZE_FIELDS,
  type SizeField,
  type SizeMethod,
  showNumber,
  sizeAsked,
} from '@/lib/plans';
import { sameKey } from '@/lib/repeat';
import { words } from '@/lib/words';
import { Working } from './working';

const w = words.size;

export function Calculator({
  project,
  titles,
  kept,
}: {
  project: string;
  titles: Record<string, string>;
  kept: () => Promise<void>;
}) {
  const [method, setMethod] = useState<SizeMethod>('one_proportion');
  const [typed, setTyped] = useState(() => firstAnswers('one_proportion'));
  const [made, setMade] = useState<{ ask: Asked; answer: Calculation }>();
  const { ask, wrong } = sizeAsked(method, typed);
  const result = useRef<HTMLHeadingElement>(null);
  useEffect(() => {
    if (made) result.current?.focus();
  }, [made]);
  const form = useSend(
    (): Errors => Object.fromEntries(wrong.map((name) => [`size-${name}`, w.wrong])),
    async () => setMade({ ask, answer: await plansApi(project).calculate(ask) }),
  );
  const one = ({ name, say, kind, optional }: SizeField) => {
    const [label, hint] = w.fields[say] ?? [say, ''];
    return (
      <Field
        key={name}
        id={`size-${name}`}
        label={label}
        plain={[kind === 'percent' && w.percent, optional && w.optional].filter(Boolean).join(', ')}
        hint={hint}
        inputMode="decimal"
        autoComplete="off"
        value={typed[name] ?? ''}
        onChange={(e) => setTyped({ ...typed, [name]: e.target.value })}
        error={form.errors[`size-${name}`]}
      />
    );
  };
  const extras = moreFields(method);
  const same = made && JSON.stringify(made.ask) === JSON.stringify(ask);
  return (
    <>
      <form noValidate onSubmit={form.submit} aria-label={w.count.join(', ')} className="max-w-2xl">
        <Problems form={form} />
        <Choice
          id="size-method"
          label={<span className="font-semibold">{w.about}</span>}
          options={w.methods}
          value={method}
          onChange={(e) => {
            const next = e.target.value as SizeMethod;
            setMethod(next);
            setTyped(firstAnswers(next));
            setMade(undefined);
          }}
        />
        {SIZE_FIELDS[method].map(one)}
        <details open={extras.some(({ name }) => form.errors[`size-${name}`]) || undefined}>
          <summary className="mb-3 flex min-h-12 w-fit cursor-pointer items-center text-intel underline">
            {w.clusters}
          </summary>
          {extras.map(one)}
        </details>
        <Button type="submit" label={w.count} busy={form.busy} />
      </form>
      {made && (
        <section aria-labelledby="size-result" className="mt-6 bg-panel p-4 sm:p-6">
          <h2 id="size-result" ref={result} tabIndex={-1} className="outline-none">
            {w.result(showNumber(made.answer.total))}
          </h2>
          <Working made={made.answer} open />
          {same ? (
            <Keep
              key={JSON.stringify(made.ask)}
              project={project}
              {...made}
              titles={titles}
              kept={kept}
            />
          ) : (
            <p role="status" className="mt-4">
              {w.changed}
            </p>
          )}
        </section>
      )}
    </>
  );
}

function Keep({
  project,
  ask,
  answer,
  titles,
  kept,
}: {
  project: string;
  ask: Asked;
  answer: Calculation;
  titles: Record<string, string>;
  kept: () => Promise<void>;
}) {
  const [source, setSource] = useState('');
  const [reference, setReference] = useState('');
  const [reasons, setReasons] = useState<Record<string, string>>({});
  const [key] = useState(sameKey);
  const form = useSend(
    (): Errors => (source.trim() ? {} : { 'size-source': w.noSource }),
    async () => {
      const body = {
        ask,
        source: source.trim(),
        reference_id: reference || null,
        reasons: Object.fromEntries(
          Object.entries(reasons)
            .map(([name, why]) => [name, why.trim()])
            .filter(([, why]) => why),
        ),
      };
      await plansApi(project).keepSize(body, key(body));
      await kept();
    },
  );
  return (
    <form
      noValidate
      onSubmit={form.submit}
      aria-label={w.keepTitle.join(', ')}
      className="mt-6 max-w-2xl border-t border-line pt-4"
    >
      <h3>
        <Titled of={w.keepTitle} />
      </h3>
      <p className="my-3">{w.keepHelp}</p>
      <Problems form={form} />
      <Area
        id="size-source"
        label={w.source}
        hint={w.sourceHint}
        maxLength={5000}
        value={source}
        onChange={(e) => setSource(e.target.value)}
        error={form.errors['size-source']}
      />
      {Object.keys(titles).length > 0 && (
        <Choice
          id="size-reference"
          label={<span className="font-semibold">{`${w.reference} (${words.optional})`}</span>}
          empty={w.noReference}
          options={titles}
          value={reference}
          onChange={(e) => setReference(e.target.value)}
        />
      )}
      {answer.inputs
        .filter((one) => !one.expected)
        .map(({ name, value }) => (
          <Field
            key={name}
            id={`size-why-${name.replaceAll(' ', '-')}`}
            label={w.reason(`${name} (${showNumber(value)})`)}
            plain={words.optional}
            maxLength={500}
            value={reasons[name] ?? ''}
            onChange={(e) => setReasons({ ...reasons, [name]: e.target.value })}
          />
        ))}
      <Button type="submit" label={w.keep} busy={form.busy} />
    </form>
  );
}
