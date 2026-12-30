'use client';

import { useState } from 'react';
import { Button, Titled } from '@/components/button';
import { Area, Choice, type Errors, Field, Problems, useSend } from '@/components/form';
import { Refusal } from '@/lib/api';
import { numberFrom, plansApi } from '@/lib/plans';
import { words } from '@/lib/words';
import type { Shared } from './plan';

const w = words.plan;

/** What holds for the whole plan. A form while it is a draft, and plain facts after that. */
export function Basics({ change, ...shared }: Shared & { change: boolean }) {
  const { plan, names } = shared;
  return (
    <section className="mt-8">
      <h3 className="mb-3">
        <Titled of={w.basics} />
      </h3>
      {change ? (
        <Form {...shared} />
      ) : (
        <dl className="max-w-prose">
          {[
            [
              w.outcome,
              plan.primary_outcome_id
                ? (names.get(plan.primary_outcome_id) ?? w.gone)
                : w.noOutcome,
            ],
            [w.level, String(plan.significance_level)],
            [w.missing, plan.missing_data_approach || w.unstated],
            [w.subgroups, plan.subgroups.join(', ') || w.noSubgroups],
          ].map(([name, value]) => (
            <div key={name} className="border-b border-raised py-2">
              <dt className="text-small text-dust">{name}</dt>
              <dd className="whitespace-pre-line">{value}</dd>
            </div>
          ))}
        </dl>
      )}
    </section>
  );
}

function Form({ project, plan, parts, names, say, put, refresh }: Shared) {
  const [outcome, setOutcome] = useState(plan.primary_outcome_id ?? '');
  const [level, setLevel] = useState(String(plan.significance_level));
  const [missing, setMissing] = useState(plan.missing_data_approach ?? '');
  const [groups, setGroups] = useState(plan.subgroups.join('\n'));
  const number = numberFrom(level);
  const form = useSend(
    (): Errors => (number >= 0.001 && number <= 0.2 ? {} : { 'plan-level': w.levelWrong }),
    async () => {
      try {
        put(
          await plansApi(project).write(
            plan.id,
            {
              significance_level: number,
              primary_outcome_id: outcome || null,
              missing_data_approach: missing.trim() || null,
              subgroups: groups
                .split('\n')
                .map((one) => one.trim())
                .filter(Boolean),
            },
            plan.row_version,
          ),
        );
      } catch (problem) {
        // What was typed is lost only if the page takes the newer one, so the refusal says it first.
        if (!(problem instanceof Refusal && problem.status === 412)) throw problem;
        await refresh();
        say(problem.inFull, { bad: true });
        return;
      }
      say(w.saved);
    },
  );
  const variables = parts.filter((one) => one.kind === 'variable');
  return (
    <form noValidate onSubmit={form.submit} aria-label={w.basics.join(', ')} className="max-w-2xl">
      <Problems form={form} />
      <Choice
        id="plan-outcome"
        label={<span className="font-semibold">{w.outcome}</span>}
        hint={w.outcomeHint}
        empty={w.noOutcome}
        options={Object.fromEntries(variables.map((one) => [one.id, names.get(one.id) ?? '']))}
        value={outcome}
        onChange={(e) => setOutcome(e.target.value)}
      />
      <Area
        id="plan-missing"
        label={w.missing}
        hint={w.missingHint}
        maxLength={5000}
        value={missing}
        onChange={(e) => setMissing(e.target.value)}
      />
      <Field
        id="plan-level"
        label={w.level}
        hint={w.levelHint}
        inputMode="decimal"
        autoComplete="off"
        value={level}
        onChange={(e) => setLevel(e.target.value)}
        error={form.errors['plan-level']}
      />
      <Area
        id="plan-subgroups"
        label={`${w.subgroups} (${words.optional})`}
        hint={w.subgroupsHint}
        maxLength={5000}
        value={groups}
        onChange={(e) => setGroups(e.target.value)}
      />
      <Button type="submit" label={w.save} kind="quiet" busy={form.busy} />
    </form>
  );
}
