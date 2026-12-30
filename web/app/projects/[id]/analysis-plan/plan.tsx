'use client';

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import Link from 'next/link';
import { useState } from 'react';
import { AreaHead, Brief, Notice } from '@/components/area-head';
import { Button, linkLook, Titled, TwoLines } from '@/components/button';
import { Frame } from '@/components/frame';
import { type Say, useSaid } from '@/components/said';
import { Fault, isMissing, Loading, Missing } from '@/components/states';
import { Refusal } from '@/lib/api';
import { areaPath } from '@/lib/areas';
import { isLook } from '@/lib/look';
import { type Plan, type Plans, plansApi, plansKey, standing, statusOf } from '@/lib/plans';
import { sameKey } from '@/lib/repeat';
import { inOrder, namesOf, type Part, studyApi, studyKey } from '@/lib/research';
import { showTime, words } from '@/lib/words';
import { Basics } from './basics';
import { Lock } from './lock';
import { Steps } from './steps';

const w = words.plan;

export function PlanPage({ project }: { project: string }) {
  return <Frame>{() => <Desk project={project} />}</Frame>;
}

function Desk({ project }: { project: string }) {
  const looking = isLook(project);
  const calls = plansApi(project);
  const store = useQueryClient();
  const { say, shown } = useSaid();
  const [chosen, setChosen] = useState<string>();
  const [key] = useState(sameKey);
  const plans = useQuery({ queryKey: plansKey(project), queryFn: calls.every });
  const study = useQuery({ queryKey: studyKey(project), queryFn: studyApi(project).show });
  const make = useMutation({
    mutationFn: () => calls.make(key(plans.data?.plans.length)),
    onSuccess: async (made) => {
      store.setQueryData([...plansKey(project), made.id], made);
      await store.invalidateQueries({ queryKey: plansKey(project) });
      setChosen(made.id);
    },
  });
  const error = plans.error ?? study.error;
  if (isMissing(error)) return <Missing />;
  if (!plans.data || !study.data) {
    const again = () => Promise.all([plans.refetch(), study.refetch()]);
    return error ? <Fault error={error} again={again} /> : <Loading />;
  }
  const lines = plans.data.plans;
  const here = lines.find((one) => one.id === chosen) ?? lines[0];
  const draft = lines.some((one) => one.status === 'draft');
  const start = !looking && !draft && (
    <Button
      label={lines.length ? w.again : w.make}
      kind={lines.length ? 'quiet' : 'main'}
      busy={make.isPending}
      onClick={() => make.mutate()}
    />
  );
  return (
    <>
      <AreaHead area="plan">{lines.length > 0 && start}</AreaHead>
      {!looking && <Brief>{w.help}</Brief>}
      {shown}
      {make.error instanceof Refusal && (
        <p role="alert" className="mb-4 text-alert">
          {make.error.inFull}
        </p>
      )}
      {here ? (
        <OnePlan
          key={here.id}
          id={here.id}
          project={project}
          plans={plans.data}
          parts={inOrder(study.data.components)}
          looking={looking}
          say={say}
        />
      ) : (
        <>
          <p className="mb-4">{looking ? w.noneThere : w.none}</p>
          {start}
        </>
      )}
      {lines.length > 1 && (
        <section className="mt-10">
          <h2 className="mb-2">
            <Titled of={w.versions} />
          </h2>
          <ul className="flex flex-wrap gap-2">
            {lines.map((one) => (
              <li key={one.id}>
                <button
                  type="button"
                  aria-current={one.id === here?.id ? 'true' : undefined}
                  onClick={() => setChosen(one.id)}
                  className="min-h-12 cursor-pointer border border-line px-3 text-left hover:bg-raised aria-[current]:border-brass aria-[current]:bg-raised"
                >
                  {w.version(one.number)}
                  <span className="text-small text-dust"> · {statusOf(one)}</span>
                </button>
              </li>
            ))}
          </ul>
        </section>
      )}
      <Log plans={plans.data} />
    </>
  );
}

export type Shared = {
  project: string;
  plan: Plan;
  parts: Part[];
  names: Map<string, string>;
  say: Say;
  /** Puts the newest plan on screen. */
  put: (plan: Plan) => void;
  /** Asks for the plan again, after it was changed somewhere else. */
  refresh: () => Promise<unknown>;
};

function OnePlan({
  id,
  project,
  plans,
  parts,
  looking,
  say,
}: {
  id: string;
  project: string;
  plans: Plans;
  parts: Part[];
  looking: boolean;
  say: Say;
}) {
  const store = useQueryClient();
  const queryKey = [...plansKey(project), id];
  const { data, error, refetch } = useQuery({
    queryKey,
    queryFn: () => plansApi(project).show(id),
  });
  const [locking, setLocking] = useState(false);
  if (!data) return error ? <Fault error={error} again={refetch} /> : <Loading />;
  const names = namesOf(parts);
  const shared: Shared = {
    ...{ project, plan: data, parts, names, say },
    put: (plan) => store.setQueryData(queryKey, plan),
    refresh: refetch,
  };
  const draft = data.status === 'draft';
  const change = draft && !looking;
  const problems = [
    ...data.problems,
    ...data.steps.flatMap((step) =>
      step.problems.map((one) => `${names.get(step.objective_id) ?? w.gone}: ${one}`),
    ),
  ];
  const old = standing(plans);
  return (
    <>
      <h2>
        {w.version(data.number)}
        <span className="text-dust"> · {statusOf(data)}</span>
      </h2>
      {data.locked_at && (
        <div className="mt-1 mb-4">
          <p>
            <span aria-hidden="true" className="text-clear">
              ●{' '}
            </span>
            {w.lockedAt(showTime(data.locked_at))}
          </p>
          {data.checksum && (
            <details>
              <summary className="flex min-h-12 w-fit cursor-pointer items-center text-small text-intel underline">
                {w.seal}
              </summary>
              <p className="max-w-prose text-small">{w.sealHelp}</p>
              <p className="wrap-anywhere text-small text-dust">{data.checksum}</p>
            </details>
          )}
        </div>
      )}
      {draft && old && <p className="mt-1 mb-4 max-w-prose">{w.againHelp}</p>}
      {data.made_after_data && <Notice>{w.afterData}</Notice>}
      {data.out_of_date.length > 0 && (
        <Notice>
          <p>{w.dated}</p>
          <ul className="list-disc pl-6">
            {data.out_of_date.map((one) => (
              <li key={one}>{names.get(one) ?? w.gone}</li>
            ))}
          </ul>
        </Notice>
      )}
      <Steps {...shared} change={change} />
      <Basics key={data.row_version} {...shared} change={change} />
      {change && (
        <section aria-label={w.lock.join(', ')} className="mt-8">
          {problems.length > 0 ? (
            <Notice>
              <p className="font-semibold">{w.fix}</p>
              <ul className="list-disc pl-6">
                {problems.map((one) => (
                  <li key={one}>{one}</li>
                ))}
              </ul>
              {!parts.some((one) => one.kind === 'objective' && one.status === 'confirmed') && (
                <Link href={areaPath(project, 'structure')} className={`mt-3 ${linkLook('quiet')}`}>
                  <TwoLines of={w.toStudy} />
                </Link>
              )}
            </Notice>
          ) : locking ? (
            <Lock
              {...shared}
              replaces={!!old}
              seen={plans.data_seen}
              close={() => setLocking(false)}
            />
          ) : (
            <Button label={w.lock} onClick={() => setLocking(true)} />
          )}
        </section>
      )}
    </>
  );
}

function Log({ plans }: { plans: Plans }) {
  if (!plans.changes.length) return null;
  return (
    <section className="mt-10">
      <h2 className="mb-2">
        <Titled of={w.log} />
      </h2>
      <ol>
        {plans.changes.map((one) => (
          <li key={one.to_number} className="border-b border-raised py-3">
            <h3>
              {w.logLine(one.from_number, one.to_number)}
              <span className="text-small font-normal text-dust"> · {showTime(one.made_at)}</span>
            </h3>
            <p className="max-w-prose whitespace-pre-line">{one.reason}</p>
            <ul className="list-disc pl-6">
              {one.changes.map((line) => (
                <li key={line}>{line}</li>
              ))}
            </ul>
            <p className="text-small text-dust">
              {one.data_already_seen ? w.logSeen : w.logUnseen}
            </p>
          </li>
        ))}
      </ol>
    </section>
  );
}
