'use client';

import { useMutation, useQuery } from '@tanstack/react-query';
import { useEffect, useRef, useState } from 'react';
import { Button, Titled } from '@/components/button';
import { Choice, type Errors, Field, Problems, useSend } from '@/components/form';
import { Fault } from '@/components/states';
import { Refusal } from '@/lib/api';
import { type CountLine, type FormOfOperator, fieldApi, targetFrom } from '@/lib/fieldwork';
import { formKey, formsApi } from '@/lib/forms';
import { isLook } from '@/lib/look';
import { showTime, words } from '@/lib/words';
import { useForms } from '../../parts';
import type { Shared } from './operator';

const w = words.fieldwork.operator;

/** The forms that an operator has or had, and how far they are with each. */
export function FormsOf({ counts, ...shared }: Shared & { counts?: CountLine[] }) {
  const { project, operator, say, again } = shared;
  /** The form to give, or an empty text if it is still to be chosen. */
  const [giving, setGiving] = useState<string>();
  const change = !isLook(project) && operator.state !== 'stood_down';
  const takeBack = useMutation({
    mutationFn: (form: FormOfOperator) =>
      fieldApi(project).takeBack(operator.id, form.instrument_id),
    onSuccess: async (_, form) => {
      await again();
      say(w.tookBack(form.title));
    },
    onError: (problem) => {
      if (!(problem instanceof Refusal)) throw problem;
      say(problem.inFull, { bad: true });
    },
  });
  // What the operator has now comes first.
  const forms = operator.forms.toSorted((a, b) => Number(!!a.ended_at) - Number(!!b.ended_at));
  return (
    <section aria-labelledby="forms" className="mt-10 border-t border-raised pt-6">
      <h2 id="forms">
        <Titled of={w.forms} />
      </h2>
      {!forms.length && <p className="mt-3">{w.noForms}</p>}
      <ul>
        {forms.map((form, n) => {
          const first = forms.findIndex((one) => one.instrument_id === form.instrument_id) === n;
          const got = counts?.find((one) => one.instrument_id === form.instrument_id);
          return (
            <li
              key={`${form.instrument_id} ${form.number}`}
              className="flex flex-wrap items-center justify-between gap-x-6 gap-y-2 border-b border-raised py-3"
            >
              <div className="min-w-0 flex-1 basis-60">
                <p className="font-semibold">
                  {words.fieldwork.formVersion(form.title, form.number)}
                </p>
                {/* Counted for the form, so said once, whatever versions there were. */}
                {first && counts && (
                  <p>{w.got(got?.received ?? 0, form.ended_at ? null : form.target)}</p>
                )}
                <p className="text-small text-dust">
                  {form.ended_at
                    ? w.ended(showTime(form.ended_at))
                    : `${w.given(showTime(form.given_at))}${form.open ? '' : `. ${w.away}`}`}
                </p>
              </div>
              {change && !form.ended_at && (
                <div className="flex flex-wrap gap-2">
                  {form.open && (
                    <Button
                      kind="quiet"
                      label={w.change}
                      aria-label={`${w.change}: ${form.title}`}
                      onClick={() => setGiving(form.instrument_id)}
                    />
                  )}
                  <Button
                    kind="quiet"
                    label={w.takeBack}
                    aria-label={w.takeBackOf(form.title)}
                    busy={takeBack.isPending && takeBack.variables === form}
                    onClick={() => takeBack.mutate(form)}
                  />
                </div>
              )}
            </li>
          );
        })}
      </ul>
      {change &&
        (giving === undefined ? (
          <Button
            label={w.give}
            kind={forms.some((one) => one.open) ? 'quiet' : 'main'}
            className="mt-4"
            onClick={() => setGiving('')}
          />
        ) : (
          <Give key={giving} {...shared} first={giving} close={() => setGiving(undefined)} />
        ))}
    </section>
  );
}

function Give({
  project,
  operator,
  say,
  again,
  first,
  close,
}: Shared & { first: string; close: () => void }) {
  const has = (id: string) => operator.forms.find((f) => f.instrument_id === id && !f.ended_at);
  const goal = (id: string) => String(has(id)?.target ?? '');
  const [chosen, setChosen] = useState(first);
  const [number, setNumber] = useState('');
  const [target, setTarget] = useState(goal(first));
  const forms = useForms(project);
  const one = useQuery({
    queryKey: [...formKey(project, chosen), 'shown'],
    queryFn: () => formsApi(project).show(chosen),
    enabled: !!chosen,
  });
  const versions = one.data?.published.filter((v) => !v.retired_at).map((v) => v.number) ?? [];
  const version = Number(number) || versions[0];
  const head = useRef<HTMLHeadingElement>(null);
  useEffect(() => head.current?.focus(), []);
  const form = useSend(
    (): Errors => ({
      ...(chosen && version ? {} : { 'give-form': w.noChoice }),
      ...(Number.isNaN(targetFrom(target)) ? { target: w.wrongTarget } : {}),
    }),
    async () => {
      const body = { instrument_id: chosen, number: version ?? 0, target: targetFrom(target) };
      await fieldApi(project).give(operator.id, body);
      await again();
      close();
      say(w.gave(one.data?.title ?? ''));
    },
  );
  const open = forms.data?.filter((f) => f.published_number && !f.archived_at) ?? [];
  const now = has(chosen);
  const error = forms.error ?? one.error;
  return (
    <form
      noValidate
      onSubmit={form.submit}
      aria-labelledby="give"
      className="mt-4 max-w-2xl border-t-[3px] border-brass bg-panel p-4 sm:p-6"
    >
      <h3
        id="give"
        ref={head}
        tabIndex={-1}
        className="mb-4 font-label text-heading font-semibold uppercase outline-none"
      >
        <Titled of={w.give} />
      </h3>
      <Problems form={form} />
      {error && (
        <Fault error={error} again={() => (forms.error ? forms.refetch() : one.refetch())} />
      )}
      {forms.data && !open.length && <p className="mb-4">{words.fieldwork.team.noForms}</p>}
      <Choice
        id="give-form"
        label={<span className="font-semibold">{w.form}</span>}
        empty={w.chooseForm}
        options={Object.fromEntries(open.map((f) => [f.id, f.title]))}
        value={chosen}
        onChange={(e) => {
          setChosen(e.target.value);
          setNumber('');
          setTarget(goal(e.target.value));
        }}
      />
      {versions.length > 1 && (
        <Choice
          id="give-version"
          label={<span className="font-semibold">{w.version}</span>}
          options={Object.fromEntries(versions.map((n) => [n, words.forms.version(n)]))}
          value={version}
          onChange={(e) => setNumber(e.target.value)}
        />
      )}
      {now && version && now.number !== version && <p className="mb-4">{w.replaces(now.number)}</p>}
      <Field
        id="target"
        label={w.target}
        plain={words.optional}
        hint={w.targetHint}
        inputMode="numeric"
        autoComplete="off"
        maxLength={12}
        value={target}
        onChange={(e) => setTarget(e.target.value)}
        error={form.errors.target}
      />
      <div className="flex flex-wrap gap-2">
        <Button kind="quiet" label={words.fieldwork.cancel} data-sound="back" onClick={close} />
        <Button type="submit" label={w.giveGo} busy={form.busy || one.isLoading} />
      </div>
    </form>
  );
}
