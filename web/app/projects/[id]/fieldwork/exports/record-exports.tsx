'use client';

import { useQuery, useQueryClient } from '@tanstack/react-query';
import Link from 'next/link';
import { useState } from 'react';
import { Button, linkLook, Titled, TwoLines } from '@/components/button';
import { Choice, type Errors, Pick, Problems, useSend } from '@/components/form';
import { Frame } from '@/components/frame';
import { useSaid } from '@/components/said';
import { Fault, isMissing, Loading, Missing } from '@/components/states';
import { areaPath } from '@/lib/areas';
import {
  type AskRecords,
  fieldApi,
  firstLanguage,
  questionsOf,
  RECORD_STATES,
  type RecordState,
  recordExportsKey,
} from '@/lib/fieldwork';
import { inWords } from '@/lib/form-words';
import type { InstrumentLine } from '@/lib/forms';
import { isLook } from '@/lib/look';
import { sameKey } from '@/lib/repeat';
import { words } from '@/lib/words';
import { FieldHead, useForms, useVersion } from '../parts';
import { OneExport } from './one-export';

const w = words.fieldwork.exports;

export function RecordExportsPage({ project }: { project: string }) {
  return <Frame>{() => <Desk project={project} />}</Frame>;
}

function Desk({ project }: { project: string }) {
  const looking = isLook(project);
  const { say, shown } = useSaid();
  const forms = useForms(project);
  const { data, error, refetch } = useQuery({
    queryKey: recordExportsKey(project),
    queryFn: fieldApi(project).exports,
  });
  if (isMissing(error)) return <Missing back={looking ? '/admin/people' : '/home'} />;
  const published = forms.data?.filter((one) => one.published_number) ?? [];
  const titles = new Map(published.map((one) => [one.id, one.title]));
  return (
    <>
      <FieldHead project={project} part="exports" help={w.help} />
      {forms.error && !forms.data && <Fault error={forms.error} again={forms.refetch} />}
      {!looking &&
        forms.data &&
        (published.length ? (
          <Make project={project} forms={published} say={say} />
        ) : (
          <>
            <p className="mb-3">{w.noForms}</p>
            <Link href={areaPath(project, 'loadout')} className={linkLook('quiet')}>
              <TwoLines of={words.fieldwork.team.toForms} />
            </Link>
          </>
        ))}
      <section aria-labelledby="past" className="mt-10 max-w-3xl">
        <h2 id="past" className="mb-3">
          <Titled of={w.list} />
        </h2>
        {shown}
        {error && !data ? <Fault error={error} again={refetch} /> : !data && <Loading />}
        {data?.length === 0 && <p>{looking ? w.noneThere : w.none}</p>}
        <ul>
          {data?.map((one) => (
            <li key={one.id} className="border-b border-raised py-4">
              <OneExport
                project={project}
                first={one}
                title={titles.get(one.form) ?? words.fieldwork.unknownForm}
              />
            </li>
          ))}
        </ul>
      </section>
    </>
  );
}

const FORMATS = Object.keys(w.formats) as AskRecords['format'][];
const CHOICES = Object.keys(w.choice) as AskRecords['choices'][];

function Make({
  project,
  forms,
  say,
}: {
  project: string;
  forms: InstrumentLine[];
  say: (text: string) => void;
}) {
  const store = useQueryClient();
  const [form, setForm] = useState(forms[0]?.id ?? '');
  const [format, setFormat] = useState<AskRecords['format']>('xlsx');
  const [states, setStates] = useState<RecordState[]>(['new', 'review', 'accepted', 'flagged']);
  const [refusals, setRefusals] = useState(false);
  const [choices, setChoices] = useState<AskRecords['choices']>('values');
  const [language, setLanguage] = useState('');
  const [names, setNames] = useState(false);
  const [sure, setSure] = useState(false);
  const [keyFor, setKeyFor] = useState(sameKey);
  const newest = forms.find((one) => one.id === form)?.published_number ?? 0;
  const definition = useVersion(project, form, newest).data?.definition;
  const languages = definition?.languages ?? [];
  const spoken = languages.find((one) => one === language) ?? languages[0];
  const identifying = definition
    ? questionsOf(definition)
        .filter((one) => one.identifier)
        .map((one) => inWords(one.label, firstLanguage(definition)) || one.key)
    : [];
  const send = useSend(
    (): Errors => ({
      ...(states.length ? {} : { 'state-new': w.noStates }),
      ...(names && !sure ? { sure: w.namesNotSure } : {}),
    }),
    async () => {
      const body: AskRecords = {
        ...{ form, format, states, refusals, choices, identifying: names },
        language: choices === 'labels' ? spoken : undefined,
      };
      await fieldApi(project).makeExport(body, keyFor(body));
      // The same choices later are a new wish, because new records may have come.
      setKeyFor(sameKey);
      setNames(false);
      setSure(false);
      await store.invalidateQueries({ queryKey: recordExportsKey(project) });
      say(w.started);
    },
  );
  return (
    <form
      noValidate
      onSubmit={send.submit}
      aria-labelledby="make"
      className="max-w-3xl border-t-[3px] border-brass bg-panel p-4 sm:p-6"
    >
      <h2 id="make" className="mb-4">
        <Titled of={w.make} />
      </h2>
      <Problems form={send} />
      <Choice
        id="export-form"
        label={<span className="font-semibold">{w.form}</span>}
        options={Object.fromEntries(forms.map((one) => [one.id, one.title]))}
        value={form}
        onChange={(e) => setForm(e.target.value)}
      />
      <Pick
        name="format"
        legend={w.format}
        from={FORMATS}
        words={w.formats}
        value={format}
        pick={setFormat}
      />
      <fieldset className="mb-4 min-w-0">
        <legend className="mb-1 font-semibold">{w.states}</legend>
        {RECORD_STATES.map((one) => (
          <Tick
            key={one}
            id={`state-${one}`}
            on={states.includes(one)}
            change={(on) =>
              setStates(RECORD_STATES.filter((s) => (s === one ? on : states.includes(s))))
            }
            label={words.fieldwork.states[one]}
            hint={w.stateHints[one]}
          />
        ))}
        <Tick
          id="refusals"
          on={refusals}
          change={setRefusals}
          label={w.refusals}
          hint={w.refusalsHint}
        />
      </fieldset>
      <Pick
        name="choices"
        legend={w.choices}
        from={CHOICES}
        words={w.choice}
        value={choices}
        pick={setChoices}
      />
      {choices === 'labels' && languages.length > 1 && (
        <Choice
          id="language"
          label={<span className="font-semibold">{w.language}</span>}
          options={Object.fromEntries(languages.map((one) => [one, nameOf(one)]))}
          value={spoken}
          onChange={(e) => setLanguage(e.target.value)}
        />
      )}
      <Tick
        id="names"
        on={names}
        change={(on) => {
          setNames(on);
          setSure(false);
        }}
        label={w.names}
        hint={w.namesHint}
      />
      {names && (
        <div className="mt-2 border-l-[3px] border-alert bg-raised p-4">
          <p className="font-semibold">
            <span aria-hidden="true" className="text-alert">
              ▲{' '}
            </span>
            {w.namesWarn}
          </p>
          <p>{w.namesBody}</p>
          {identifying.length > 0 && <p>{w.namesList(identifying.join(', '))}</p>}
          <Tick id="sure" on={sure} change={setSure} label={w.namesSure} />
        </div>
      )}
      <Button type="submit" label={w.go} busy={send.busy} className="mt-4" />
    </form>
  );
}
const nameOf = (language: string) => words.forms.languageNames[language] ?? language;

function Tick({
  id,
  on,
  change,
  label,
  hint,
}: {
  id: string;
  on: boolean;
  change: (on: boolean) => void;
  label: string;
  hint?: string;
}) {
  return (
    <label className="flex min-h-12 cursor-pointer items-center gap-3 py-1">
      <input
        type="checkbox"
        id={id}
        checked={on}
        onChange={(e) => change(e.target.checked)}
        className="size-5 shrink-0 accent-brass"
      />
      <span>
        {label}
        {hint && <span className="block text-small text-dust">{hint}</span>}
      </span>
    </label>
  );
}
