'use client';

import { useQuery, useQueryClient } from '@tanstack/react-query';
import { useEffect, useRef, useState } from 'react';
import { Button, Titled } from '@/components/button';
import { placeName } from '@/components/documents';
import { Area, Choice, type Errors, Field, Problems, useSend } from '@/components/form';
import { Refusal } from '@/lib/api';
import { sameKey } from '@/lib/repeat';
import { type Part, type PartKind, studyApi, studyKey } from '@/lib/research';
import { words } from '@/lib/words';
import type { Shared } from './part';

const w = words.research.plan;
const d = w.details;
type Details = Record<string, unknown>;
type Asked =
  | { name: string; label: string; options: Record<string, string>; empty?: string }
  | { name: string; label: string; long?: boolean; needed?: boolean };

/** What else is asked about this kind of part. Most kinds have only a text. */
function asked(
  kind: PartKind,
  details: Details,
  named: (kind: PartKind) => Record<string, string>,
) {
  const one = (name: string, label: string, options: Record<string, string>, empty?: string) =>
    ({ name, label, options, empty }) satisfies Asked;
  const all: Partial<Record<PartKind, Asked[]>> = {
    objective: [
      one('scope', d.scope, d.scopes),
      ...(details.scope === 'general'
        ? []
        : [one('general_objective_id', d.general, named('objective'), d.noOne)]),
    ],
    question: [one('objective_id', d.objective, named('objective'), d.noOne)],
    hypothesis: [
      one('question_id', d.question, named('question'), d.noOne),
      one('objective_id', d.objectiveOf, named('objective'), d.noOne),
      { name: 'null_statement', label: d.nullStatement, long: true },
    ],
    variable: [
      { name: 'name', label: d.name, needed: true },
      one('role', d.role, d.roles),
      one('measurement', d.measurement, d.measurements, d.noMeasurement),
      { name: 'operational_definition', label: d.definition, long: true },
      { name: 'unit', label: d.unit },
    ],
  };
  return all[kind] ?? [];
}

const FIRST: Partial<Record<PartKind, Details>> = {
  objective: { scope: 'specific' },
  variable: { role: 'descriptive' },
};
const string = (value: unknown) => (typeof value === 'string' ? value : '');

/** What a part says about itself besides its text and its links. */
export function detailLines(part: Part): [string, string][] {
  return asked(part.kind, part.details ?? {}, () => ({})).flatMap((one): [string, string][] => {
    const value = string(part.details?.[one.name]);
    if (!value || one.name.endsWith('_id') || one.name === 'name' || one.name === 'scope')
      return [];
    return [[one.label, 'options' in one ? (one.options[value] ?? value) : value]];
  });
}

/** Adds a part, or changes one. What a change touches is shown before it is saved. */
export function PartForm({
  part,
  project,
  study,
  names,
  places,
  many,
  say,
  close,
}: Shared & { part?: Part; close: () => void }) {
  const [kind, setKind] = useState<PartKind>(part?.kind ?? 'objective');
  const [content, setContent] = useState(part?.content ?? '');
  const [details, setDetails] = useState<Details>(part?.details ?? FIRST.objective ?? {});
  const [section, setSection] = useState('');
  const [key] = useState(sameKey);
  const store = useQueryClient();
  const box = useRef<HTMLFormElement>(null);
  useEffect(() => box.current?.querySelector<HTMLElement>('select, textarea')?.focus(), []);
  const calls = studyApi(project);
  const affected = useQuery({
    queryKey: [...studyKey(project), 'affected', part?.id, part?.version],
    queryFn: () => calls.affected(part?.id ?? ''),
    enabled: !!part,
    staleTime: 0,
  });
  const named = (wanted: PartKind) =>
    Object.fromEntries(
      study.components
        .filter((one) => one.kind === wanted && one.id !== part?.id)
        .map((one) => [one.id, names.get(one.id) ?? '']),
    );
  const fields = asked(kind, details, named);
  const at = (field: string) => `part-${part?.id ?? 'new'}-${field}`;
  const form = useSend(
    (): Errors => ({
      ...(content.trim() ? {} : { [at('content')]: w.noContent }),
      ...(kind === 'variable' && !string(details.name).trim() ? { [at('name')]: w.noName } : {}),
    }),
    async () => {
      // An empty answer is no answer. What this form does not ask about stays as it was.
      const answers = Object.fromEntries(
        Object.entries(details).map(([name, value]) => [
          name,
          typeof value === 'string' ? value.trim() || null : value,
        ]),
      );
      const text = content.trim();
      try {
        if (part) await calls.change(part.id, { content: text, details: answers }, part.version);
        else {
          const body = { kind, content: text, details: answers, section_id: section || null };
          await calls.add(body, key(body));
        }
      } catch (problem) {
        // Changed somewhere else: what was typed stays here, and the next try is on the newer one.
        if (problem instanceof Refusal && problem.status === 412) {
          await store.invalidateQueries({ queryKey: studyKey(project) });
        }
        throw problem;
      }
      await store.invalidateQueries({ queryKey: studyKey(project) });
      close();
      say(part ? w.saved(names.get(part.id) ?? '') : w.added(words.research.kinds[kind]));
    },
  );
  return (
    <form
      ref={box}
      noValidate
      onSubmit={form.submit}
      aria-label={part ? `${w.edit}: ${names.get(part.id)}` : w.addTitle.join(', ')}
      className="mb-6 border-t-[3px] border-brass bg-panel p-4 sm:p-6"
    >
      <h3 className="mb-3 font-label text-heading font-semibold">
        {part ? names.get(part.id) : <Titled of={w.addTitle} />}
      </h3>
      <div className="max-w-2xl">
        <Problems form={form} />
        {!part && (
          <Choice
            id={at('kind')}
            label={<span className="font-semibold">{w.kind}</span>}
            options={words.research.kinds}
            value={kind}
            onChange={(e) => {
              const next = e.target.value as PartKind;
              setKind(next);
              setDetails(FIRST[next] ?? {});
            }}
          />
        )}
        <Area
          id={at('content')}
          label={w.content}
          hint={w.contentHint}
          maxLength={10_000}
          value={content}
          onChange={(e) => setContent(e.target.value)}
          error={form.errors[at('content')]}
        />
        {fields.map((one) => {
          const shared = {
            id: at(one.name),
            value: string(details[one.name]),
            onChange: (e: { target: { value: string } }) =>
              setDetails({ ...details, [one.name]: e.target.value }),
          };
          if ('options' in one) {
            return (
              <Choice
                key={one.name}
                {...shared}
                label={<span className="font-semibold">{one.label}</span>}
                empty={one.empty}
                options={one.options}
              />
            );
          }
          const label = one.needed ? one.label : `${one.label} (${words.optional})`;
          return one.long ? (
            <Area key={one.name} {...shared} label={label} maxLength={10_000} />
          ) : (
            <Field
              key={one.name}
              {...shared}
              label={label}
              maxLength={500}
              error={form.errors[at(one.name)]}
            />
          );
        })}
        {!part && places.length > 0 && (
          <Choice
            id={at('section')}
            label={<span className="font-semibold">{w.section}</span>}
            empty={w.noSection}
            options={Object.fromEntries(places.map((one) => [one.id, placeName(one, many)]))}
            value={section}
            onChange={(e) => setSection(e.target.value)}
          />
        )}
        {affected.data && (
          <div className="mb-4 border-l-[3px] border-brass bg-raised p-3">
            {affected.data.components.length + affected.data.sections.length ? (
              <>
                <p className="font-semibold">{w.affects}</p>
                <ul className="list-disc pl-6">
                  {affected.data.components.map((one) => (
                    <li key={one.id}>{names.get(one.id)}</li>
                  ))}
                  {affected.data.sections.map(([id, heading]) => (
                    <li key={id}>{heading}</li>
                  ))}
                </ul>
                <p className="text-small text-dust">{w.affectsHint}</p>
              </>
            ) : (
              <p>{w.affectsNone}</p>
            )}
          </div>
        )}
        <div className="flex flex-wrap gap-2">
          <Button type="submit" label={w.save} busy={form.busy} />
          <Button kind="quiet" label={w.cancel} onClick={close} />
        </div>
      </div>
    </form>
  );
}
