'use client';

import { useMutation } from '@tanstack/react-query';
import { useState } from 'react';
import { Button, Titled } from '@/components/button';
import { Refusal } from '@/lib/api';
import { plansApi, type Step } from '@/lib/plans';
import { words } from '@/lib/words';
import type { Shared } from './plan';
import { StepForm } from './step-form';

const w = words.plan;

/** One row for each analysis: its objective, the method, the reason and the backup. */
export function Steps({ change, ...shared }: Shared & { change: boolean }) {
  const [open, setOpen] = useState<string>();
  const { plan } = shared;
  const close = () => setOpen(undefined);
  return (
    <section className="mt-4">
      <h3 className="mb-2">
        <Titled of={w.steps} />
      </h3>
      {!plan.steps.length && open !== 'new' && <p className="mb-3">{w.noSteps}</p>}
      <ol>
        {plan.steps.map((step) =>
          open === step.id ? (
            <li key={step.id}>
              <StepForm {...shared} step={step} close={close} />
            </li>
          ) : (
            <OneStep
              key={step.id}
              {...shared}
              step={step}
              edit={change ? () => setOpen(step.id) : undefined}
            />
          ),
        )}
      </ol>
      {change &&
        (open === 'new' ? (
          <StepForm {...shared} close={close} />
        ) : (
          <Button label={w.add} kind="quiet" onClick={() => setOpen('new')} className="mt-3" />
        ))}
    </section>
  );
}

function OneStep({
  project,
  plan,
  parts,
  names,
  step,
  edit,
  say,
  put,
}: Shared & { step: Step; edit?: () => void }) {
  const [asking, setAsking] = useState(false);
  const remove = useMutation({
    mutationFn: () => plansApi(project).removeStep(plan.id, step.id),
    onSuccess: (next) => {
      put(next);
      say(w.removed);
    },
  });
  const objective = parts.find((one) => one.id === step.objective_id);
  const name = names.get(step.objective_id) ?? w.gone;
  const facts = [
    [
      w.variables,
      step.variables
        .map((v) => `${v.name} (${w.roles[v.role].split(':')[0]?.toLowerCase()})`)
        .join(', '),
    ],
    [w.groups, step.groups ? String(step.groups) : ''],
    [w.question, step.question_id ? (names.get(step.question_id) ?? w.gone) : ''],
    [w.hypothesis, step.hypothesis_id ? (names.get(step.hypothesis_id) ?? w.gone) : ''],
    [w.assumes, step.assumptions.join('. ')],
    [w.backup, step.backup_name ?? ''],
  ].filter(([, value]) => value);
  return (
    <li className="border-b border-raised py-4">
      <p className="text-small text-dust">{name}</p>
      {objective && <p className="max-w-prose">{objective.content}</p>}
      <h4 className="mt-2 font-semibold">{step.method_name}</h4>
      <p className="max-w-prose whitespace-pre-line">{step.rationale}</p>
      {step.is_exploratory && (
        <p className="text-small">
          <span aria-hidden="true" className="text-brass">
            ▲{' '}
          </span>
          {w.exploratory}
        </p>
      )}
      <dl className="mt-2 max-w-prose text-small">
        {facts.map(([title, value]) => (
          <div key={title}>
            <dt className="inline text-dust">{title}: </dt>
            <dd className="inline">{value}</dd>
          </div>
        ))}
      </dl>
      {step.problems.length > 0 && (
        <ul className="mt-2 border-l-[3px] border-brass pl-3">
          {step.problems.map((one) => (
            <li key={one}>
              <span aria-hidden="true" className="text-brass">
                ▲{' '}
              </span>
              {one}
            </li>
          ))}
        </ul>
      )}
      {remove.error instanceof Refusal && (
        <p role="alert" className="mt-2 text-alert">
          {remove.error.inFull}
        </p>
      )}
      {edit &&
        (asking ? (
          <div className="mt-3">
            <p className="mb-2">{w.removeAsk}</p>
            <div className="flex flex-wrap gap-2">
              <Button kind="quiet" label={w.keep} autoFocus onClick={() => setAsking(false)} />
              <Button
                kind="danger"
                label={w.removeYes}
                busy={remove.isPending}
                onClick={() => remove.mutate()}
              />
            </div>
          </div>
        ) : (
          <div className="mt-3 flex flex-wrap gap-2">
            <Button kind="quiet" label={w.edit} aria-label={`${w.edit}: ${name}`} onClick={edit} />
            <Button
              kind="quiet"
              label={w.remove}
              aria-label={`${w.remove}: ${name}`}
              onClick={() => setAsking(true)}
            />
          </div>
        ))}
    </li>
  );
}
