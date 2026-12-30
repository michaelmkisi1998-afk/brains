'use client';

import { useQueryClient } from '@tanstack/react-query';
import { type ReactNode, useEffect, useRef, useState } from 'react';
import { Button, Titled } from '@/components/button';
import { Choice, type Errors, Field, Problems, useSend } from '@/components/form';
import { Refusal } from '@/lib/api';
import { sameKey } from '@/lib/repeat';
import {
  type Author,
  type Details,
  detailsOf,
  libraryKey,
  type Source,
  sourcesApi,
  webLink,
} from '@/lib/sources';
import type { Progress } from '@/lib/upload';
import { words } from '@/lib/words';
import { PdfField, pdfProblem, SendingPdf, usePdf } from './pdf';

const w = words.sources.form;
type Type = Details['type'];
/** The facts that are asked for as one line of text. */
type Fact = {
  [K in keyof Details]-?: Details[K] extends string ? K : never;
}[Exclude<keyof Details, 'type' | 'title'>];

/** What a reference list needs to know about each kind of source. */
const ASKED: Record<Type, (Fact | 'edition' | 'accessed' | 'editors')[]> = {
  article: ['venue', 'venue_short', 'volume', 'issue', 'pages', 'article_number'],
  book: ['editors', 'edition', 'publisher', 'place'],
  chapter: ['venue', 'editors', 'edition', 'pages', 'publisher', 'place'],
  thesis: ['label', 'publisher', 'place', 'number'],
  report: ['number', 'publisher', 'place'],
  web: ['venue', 'accessed'],
  conference: ['label', 'event', 'event_place', 'venue', 'editors', 'pages', 'publisher'],
  dataset: ['publisher', 'number'],
  other: ['venue', 'pages', 'publisher', 'place'],
};

function labelOf(name: Fact, type: Type): string {
  const label: string | Record<string, string> = w[name];
  return typeof label === 'string' ? label : (label[type] ?? label.other ?? '');
}
const hintOf = (name: Fact, type: Type) =>
  name === 'number'
    ? w.numberHint
    : name === 'label'
      ? w.labelHint[type === 'thesis' ? 'thesis' : 'other']
      : name === 'doi'
        ? w.doiHint
        : undefined;

const nobody = (): Author => ({
  ...{ family: '', given: '', suffix: '', organisation: false, unsure: false },
});
const isEmpty = (one: Author) => !one.family.trim() && !one.given.trim();
const whole = (text: string) => /^\d+$/.test(text.trim());

/** A source by hand: a new one, or an old one with its details corrected. */
export function SourceForm({
  project,
  source,
  done,
  close,
}: {
  project: string;
  source?: Source;
  /** `bad` if the source was kept but its PDF was not. */
  done: (id: string, said: string, bad?: boolean) => void;
  close: () => void;
}) {
  const [details, setDetails] = useState(() => source?.details ?? detailsOf());
  const [people, setPeople] = useState({
    authors: details.authors.length ? details.authors : [nobody()],
    editors: details.editors,
  });
  const [year, setYear] = useState(`${details.year ?? ''}`);
  const [edition, setEdition] = useState(`${details.edition ?? ''}`);
  const [pdf, setPdf] = useState<File>();
  const [sending, setSending] = useState<Progress>();
  const [key] = useState(sameKey);
  const send = usePdf(project);
  const store = useQueryClient();
  const box = useRef<HTMLFormElement>(null);
  useEffect(() => box.current?.querySelector('select')?.focus(), []);
  const { type } = details;
  const asked = ASKED[type];
  const lists = (['authors', 'editors'] as const).filter(
    (list) => list === 'authors' || asked.includes('editors'),
  );
  const form = useSend(
    () => {
      const errors: Errors = {};
      if (!details.title.trim()) errors['source-title'] = w.noTitle;
      for (const list of lists) {
        for (const [n, one] of people[list].entries()) {
          if (!isEmpty(one) && !one.family.trim()) errors[`${list}-${n}-family`] = w.noFamily;
        }
      }
      if (year.trim() && !(whole(year) && Number(year) >= 1000 && Number(year) <= 2200))
        errors['source-year'] = w.badYear;
      if (asked.includes('edition') && edition.trim() && !whole(edition))
        errors['source-edition'] = w.badNumber;
      if (details.url.trim() && !webLink(details.url.trim())) errors['source-url'] = w.badUrl;
      const fault = pdf && pdfProblem(pdf);
      if (fault) errors['source-pdf'] = fault;
      return errors;
    },
    async () => {
      const tidy = (some: Author[]) =>
        some
          .filter((one) => !isEmpty(one))
          .map((one) => ({
            ...one,
            family: one.family.trim(),
            given: one.organisation ? '' : one.given.trim(),
          }));
      const next: Details = {
        ...details,
        title: details.title.trim(),
        url: details.url.trim(),
        doi: details.doi.trim(),
        authors: tidy(people.authors),
        editors: tidy(people.editors),
        year: year.trim() ? Number(year) : null,
        edition: edition.trim() ? Number(edition) : null,
        accessed: details.accessed || null,
      };
      const calls = sourcesApi(project);
      const fresh = () => store.invalidateQueries({ queryKey: libraryKey(project) });
      if (source) {
        const { objective_ids, region, id, row_version } = source;
        try {
          await calls.change(id, { details: next, objective_ids, region }, row_version);
        } catch (problem) {
          // Changed somewhere else: what was typed stays, and the next try is on the newer one.
          if (problem instanceof Refusal && problem.status === 412) await fresh();
          throw problem;
        }
        await fresh();
        return done(id, w.saved);
      }
      const made = await calls.add(next, key(next));
      const why = pdf && (await send(made.id, pdf, setSending));
      setSending(undefined);
      await fresh();
      done(
        made.id,
        why ? words.sources.one.notSent(why) : words.sources.adding.added(made.details.title),
        !!why,
      );
    },
  );
  const put = (more: Partial<Details>) => setDetails({ ...details, ...more });
  const line = (name: Fact, more: { type?: string } = {}) => (
    <Field
      key={name}
      {...more}
      id={`source-${name}`}
      label={labelOf(name, type)}
      plain={words.optional}
      hint={hintOf(name, type)}
      maxLength={2000}
      value={details[name]}
      onChange={(e) => put({ [name]: e.target.value })}
      error={form.errors[`source-${name}`]}
    />
  );
  return (
    <form
      ref={box}
      noValidate
      onSubmit={form.submit}
      aria-label={(source ? w.editTitle : w.addTitle).join(', ')}
      className="max-w-2xl"
    >
      <h3 className="mb-3 font-label text-heading font-semibold uppercase">
        <Titled of={source ? w.editTitle : w.addTitle} />
      </h3>
      <Problems form={form} />
      <Choice
        id="source-type"
        label={<Bold>{w.type}</Bold>}
        options={w.types}
        value={type}
        onChange={(e) => put({ type: e.target.value as Type })}
      />
      <Field
        id="source-title"
        label={w.title}
        maxLength={1000}
        value={details.title}
        onChange={(e) => put({ title: e.target.value })}
        error={form.errors['source-title']}
      />
      {lists.map((list) => (
        <People
          key={list}
          list={list}
          people={people[list]}
          errors={form.errors}
          change={(some) => setPeople({ ...people, [list]: some })}
        />
      ))}
      <Field
        id="source-year"
        inputMode="numeric"
        label={w.year}
        plain={words.optional}
        value={year}
        onChange={(e) => setYear(e.target.value)}
        error={form.errors['source-year']}
      />
      {asked.map((name) => {
        if (name === 'editors') return null;
        if (name === 'edition') {
          return (
            <Field
              key={name}
              id="source-edition"
              inputMode="numeric"
              label={w.edition}
              plain={words.optional}
              value={edition}
              onChange={(e) => setEdition(e.target.value)}
              error={form.errors['source-edition']}
            />
          );
        }
        if (name === 'accessed') {
          return (
            <Field
              key={name}
              id="source-accessed"
              type="date"
              label={w.accessed}
              plain={words.optional}
              value={details.accessed ?? ''}
              onChange={(e) => put({ accessed: e.target.value })}
            />
          );
        }
        return line(name);
      })}
      {line('doi')}
      {line('url', { type: 'url' })}
      {!source && (
        <PdfField file={pdf} choose={setPdf} error={form.errors['source-pdf']} hint={w.pdfHint} />
      )}
      {sending && <SendingPdf progress={sending} />}
      <div className="flex flex-wrap gap-2">
        <Button type="submit" label={source ? w.save : w.add} busy={form.busy} />
        <Button kind="quiet" label={w.cancel} data-sound="back" onClick={close} />
      </div>
    </form>
  );
}

const Bold = ({ children }: { children: ReactNode }) => (
  <span className="font-semibold">{children}</span>
);

/** The people behind a source, one after the other, in the order of the source itself. */
function People({
  list,
  people,
  errors,
  change,
}: {
  list: 'authors' | 'editors';
  people: Author[];
  errors: Errors;
  change: (people: Author[]) => void;
}) {
  const put = (n: number, more: Partial<Author>) =>
    change(people.map((one, at) => (at === n ? { ...one, ...more, unsure: false } : one)));
  return (
    <fieldset className="mb-4 min-w-0">
      <legend className="mb-2 font-semibold">{w[list]}</legend>
      {people.map((one, n) => {
        const name = w.author[list](n + 1);
        const id = `${list}-${n}`;
        return (
          // biome-ignore lint/suspicious/noArrayIndexKey: the place in the list is what names a person here.
          <fieldset key={n} className="mb-3 min-w-0 border-l-[3px] border-line pl-3">
            <legend className="text-small text-dust">{name}</legend>
            <label className="flex min-h-11 cursor-pointer items-center gap-3">
              <input
                type="checkbox"
                checked={one.organisation}
                onChange={(e) => put(n, { organisation: e.target.checked })}
                className="size-6 shrink-0 accent-brass"
              />
              {w.organisation}
            </label>
            <div className="grid gap-x-4 sm:grid-cols-2">
              <Field
                id={`${id}-family`}
                label={one.organisation ? w.whole : w.family}
                maxLength={500}
                value={one.family}
                onChange={(e) => put(n, { family: e.target.value })}
                error={errors[`${id}-family`]}
              />
              {!one.organisation && (
                <Field
                  id={`${id}-given`}
                  label={w.given}
                  maxLength={500}
                  value={one.given}
                  onChange={(e) => put(n, { given: e.target.value })}
                />
              )}
            </div>
            <Button
              kind="quiet"
              label={w.drop}
              aria-label={`${w.drop}: ${name}`}
              onClick={() => change(people.filter((_, at) => at !== n))}
            />
          </fieldset>
        );
      })}
      <Button kind="quiet" label={w.more[list]} onClick={() => change([...people, nobody()])} />
    </fieldset>
  );
}
