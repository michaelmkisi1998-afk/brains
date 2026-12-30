'use client';

import { useQuery } from '@tanstack/react-query';
import { useEffect, useRef, useState } from 'react';
import { Button, Titled } from '@/components/button';
import { Area, Choice, type Errors, Field, Problems, useSend } from '@/components/form';
import { Refusal } from '@/lib/api';
import { numberFrom, plansApi, plansKey, type Role, type Step } from '@/lib/plans';
import { sameKey } from '@/lib/repeat';
import type { PartKind } from '@/lib/research';
import { words } from '@/lib/words';
import type { Shared } from './plan';

const w = words.plan;
type Row = { key: string; variable: string; role: Role | '' };
const row = (variable = '', role: Role | '' = ''): Row => ({
  ...{ key: crypto.randomUUID(), variable, role },
});

/** Plans one analysis. BRAINS says which method fits, and the researcher decides. */
export function StepForm({
  project,
  plan,
  parts,
  names,
  step,
  say,
  put,
  refresh,
  close,
}: Shared & { step?: Step; close: () => void }) {
  const calls = plansApi(project);
  const [objective, setObjective] = useState(step?.objective_id ?? '');
  const [question, setQuestion] = useState(step?.question_id ?? '');
  const [hypothesis, setHypothesis] = useState(step?.hypothesis_id ?? '');
  const [rows, setRows] = useState<Row[]>(
    () => step?.variables.map((one) => row(one.variable_id, one.role)) ?? [row()],
  );
  const [groups, setGroups] = useState(step?.groups ? String(step.groups) : '');
  const [method, setMethod] = useState(step?.method ?? '');
  const [backup, setBackup] = useState(step?.backup_method ?? '');
  const [why, setWhy] = useState(step?.rationale ?? '');
  const [key] = useState(sameKey);
  const box = useRef<HTMLFormElement>(null);
  useEffect(() => box.current?.querySelector<HTMLElement>('select')?.focus(), []);

  const methods = useQuery({
    queryKey: ['projects', project, 'methods'],
    queryFn: calls.methods,
    staleTime: Number.POSITIVE_INFINITY,
  });
  const used = rows.filter((one) => one.variable || one.role);
  const whole = used.filter((one): one is Row & { role: Role } => !!one.variable && !!one.role);
  const variables = whole.map((one) => ({ variable_id: one.variable, role: one.role }));
  const count = groups.trim() ? numberFrom(groups) : null;
  const countRight = count === null || (Number.isInteger(count) && count >= 2 && count <= 50);
  const about = { variables, groups: countRight ? count : null };
  const advice = useQuery({
    queryKey: [...plansKey(project), 'advice', about],
    queryFn: () => calls.suggest(about),
    enabled: variables.length > 0,
    placeholderData: (old) => old,
  });

  const form = useSend(
    (): Errors => ({
      ...(objective ? {} : { 'step-objective': w.chooseObjective }),
      ...(whole.length < used.length
        ? { 'step-variables': w.chooseVariable }
        : new Set(whole.map((one) => one.variable + one.role)).size < whole.length
          ? { 'step-variables': w.twice }
          : {}),
      ...(countRight ? {} : { 'step-groups': w.groupsWrong }),
      ...(method ? {} : { 'step-method': w.chooseMethod }),
      ...(backup && backup === method ? { 'step-backup': w.sameBackup } : {}),
      ...(why.trim() ? {} : { 'step-why': w.noWhy }),
    }),
    async () => {
      const body = {
        objective_id: objective,
        question_id: question || null,
        hypothesis_id: hypothesis || null,
        method,
        backup_method: backup || null,
        groups: count,
        rationale: why.trim(),
        variables,
      };
      try {
        put(
          step
            ? await calls.changeStep(plan.id, step.id, body, step.row_version)
            : await calls.addStep(plan.id, body, key(body)),
        );
      } catch (problem) {
        // Changed somewhere else: what was typed stays, and the next try is on the newer one.
        if (problem instanceof Refusal && problem.status === 412) await refresh();
        throw problem;
      }
      close();
      say(w.stepSaved);
    },
  );
  const named = (kind: PartKind) =>
    Object.fromEntries(
      parts
        .filter(
          (one) =>
            one.kind === kind &&
            (kind !== 'objective' ||
              one.id === step?.objective_id ||
              (one.status === 'confirmed' && one.details?.scope !== 'general')),
        )
        .map((one) => [
          one.id,
          kind === 'variable' ? (names.get(one.id) ?? '') : `${names.get(one.id)}: ${one.content}`,
        ]),
    );
  const objectives = named('objective');
  const known = named('variable');
  const list = Object.fromEntries((methods.data ?? []).map((one) => [one.key, one.name]));
  const now = methods.data?.find((one) => one.key === method);
  const set = (at: string, more: Partial<Row>) =>
    setRows(rows.map((one) => (one.key === at ? { ...one, ...more } : one)));
  const title = step ? `${w.edit}: ${names.get(step.objective_id) ?? w.gone}` : w.add.join(', ');
  return (
    <form
      ref={box}
      noValidate
      onSubmit={form.submit}
      aria-label={title}
      className="my-4 border-t-[3px] border-brass bg-panel p-4 sm:p-6"
    >
      <h4 className="mb-3 font-label text-heading font-semibold">
        {step ? title : <Titled of={w.add} />}
      </h4>
      <div className="max-w-2xl">
        <Problems form={form} />
        {!Object.keys(objectives).length && <p className="mb-4">{w.noObjectives}</p>}
        <Choice
          id="step-objective"
          label={<span className="font-semibold">{w.objective}</span>}
          empty={w.choose}
          options={objectives}
          value={objective}
          onChange={(e) => setObjective(e.target.value)}
        />
        {(
          [
            ['question', question, setQuestion],
            ['hypothesis', hypothesis, setHypothesis],
          ] as const
        ).map(
          ([kind, value, change]) =>
            Object.keys(named(kind)).length > 0 && (
              <Choice
                key={kind}
                id={`step-${kind}`}
                label={<span className="font-semibold">{`${w[kind]} (${words.optional})`}</span>}
                empty={w.none1}
                options={named(kind)}
                value={value}
                onChange={(e) => change(e.target.value)}
              />
            ),
        )}
        <fieldset id="step-variables" tabIndex={-1} className="mb-4 min-w-0">
          <legend className="font-semibold">{w.variables}</legend>
          <p className="text-small text-dust">
            {Object.keys(known).length ? w.variablesHint : w.noVariables}
          </p>
          {Object.keys(known).length > 0 && (
            <>
              {rows.map((one, n) => (
                <div key={one.key} className="mt-2 flex flex-wrap items-stretch gap-2">
                  <Pick
                    label={w.variable(n + 1)}
                    options={known}
                    value={one.variable}
                    change={(variable) => set(one.key, { variable })}
                  />
                  <Pick
                    label={w.role(n + 1)}
                    options={w.roles}
                    value={one.role}
                    change={(role) => set(one.key, { role: role as Role })}
                  />
                  <button
                    type="button"
                    aria-label={w.removeVariable(n + 1)}
                    onClick={() => setRows(rows.filter((other) => other.key !== one.key))}
                    className="size-12 cursor-pointer border border-line hover:bg-raised"
                  >
                    <span aria-hidden="true">×</span>
                  </button>
                </div>
              ))}
              {rows.length < 60 && (
                <Button
                  kind="quiet"
                  label={w.addVariable}
                  className="mt-2"
                  onClick={() => setRows([...rows, row()])}
                />
              )}
            </>
          )}
        </fieldset>
        {(now?.asks_groups || groups || whole.some((one) => one.role === 'group')) && (
          <Field
            id="step-groups"
            label={w.groups}
            hint={w.groupsHint}
            inputMode="numeric"
            autoComplete="off"
            value={groups}
            onChange={(e) => setGroups(e.target.value)}
            error={form.errors['step-groups']}
          />
        )}
        {advice.data && variables.length > 0 && (
          <div role="status" className="mb-4 border-l-[3px] border-intel bg-raised p-3">
            <p className="text-small text-dust">{w.advice.join(' · ')}</p>
            {advice.data.method_name && <p className="font-semibold">{advice.data.method_name}</p>}
            <p>{advice.data.why}</p>
            {advice.data.method && advice.data.method !== method && (
              <Button
                kind="quiet"
                label={w.use}
                className="mt-2"
                onClick={() => {
                  setMethod(advice.data.method ?? '');
                  setBackup(advice.data.backup_method ?? '');
                  if (!why.trim()) setWhy(advice.data.why);
                }}
              />
            )}
          </div>
        )}
        <Choice
          id="step-method"
          label={<span className="font-semibold">{w.method}</span>}
          hint={now?.does}
          empty={w.choose}
          options={list}
          value={method}
          onChange={(e) => {
            setMethod(e.target.value);
            setBackup(methods.data?.find((one) => one.key === e.target.value)?.backup ?? '');
          }}
        />
        {now && now.assumes.length > 0 && (
          <div className="mb-4 text-small">
            <p className="text-dust">{w.assumes}:</p>
            <ul className="list-disc pl-6">
              {now.assumes.map((one) => (
                <li key={one}>{one}</li>
              ))}
            </ul>
          </div>
        )}
        <Choice
          id="step-backup"
          label={<span className="font-semibold">{w.backup}</span>}
          hint={w.backupHint}
          empty={w.noBackup}
          options={list}
          value={backup}
          onChange={(e) => setBackup(e.target.value)}
        />
        <Area
          id="step-why"
          label={w.why}
          maxLength={5000}
          value={why}
          onChange={(e) => setWhy(e.target.value)}
          error={form.errors['step-why']}
        />
        <div className="flex flex-wrap gap-2">
          <Button type="submit" label={w.save} busy={form.busy} />
          <Button kind="quiet" label={w.cancel} onClick={close} />
        </div>
      </div>
    </form>
  );
}

function Pick({
  label,
  options,
  value,
  change,
}: {
  label: string;
  options: Record<string, string>;
  value: string;
  change: (value: string) => void;
}) {
  return (
    <select
      aria-label={label}
      value={value}
      onChange={(e) => change(e.target.value)}
      className="min-h-12 min-w-0 flex-1 basis-48 border border-line bg-raised px-3 text-bone"
    >
      <option value="">{w.choose}</option>
      {Object.entries(options).map(([id, text]) => (
        <option key={id} value={id}>
          {text}
        </option>
      ))}
    </select>
  );
}
