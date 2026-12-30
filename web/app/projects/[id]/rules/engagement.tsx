'use client';

import { useQuery, useQueryClient } from '@tanstack/react-query';
import Link from 'next/link';
import { useRef, useState } from 'react';
import { Brief } from '@/components/area-head';
import { Button, Titled } from '@/components/button';
import { Choice } from '@/components/form';
import { Frame } from '@/components/frame';
import { Fault, isMissing, Loading, Missing } from '@/components/states';
import { Refusal } from '@/lib/api';
import { isLook } from '@/lib/look';
import {
  type Change,
  changes,
  GROUPS,
  noPageRules,
  type Rule,
  type RuleKind,
  type Rules,
  rulesApi,
  rulesKey,
  schoolChanges,
  schoolStates,
  schools,
} from '@/lib/rules';
import { words } from '@/lib/words';
import { Changes } from './changes';
import { OneRule } from './one-rule';

const w = words.rules;
const other = (kind: RuleKind): RuleKind => (kind === 'proposal' ? 'dissertation' : 'proposal');

export function Engagement({ project, first }: { project: string; first: RuleKind }) {
  return <Frame>{() => <Desk project={project} first={first} />}</Frame>;
}

type News = { title: string; changes?: Change[] };

function Desk({ project, first }: { project: string; first: RuleKind }) {
  const looking = isLook(project);
  const [kind, setKind] = useState(first);
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState('');
  const [news, setNews] = useState<News>();
  const box = useRef<HTMLDivElement>(null);
  const line = useRef(Promise.resolve());
  const store = useQueryClient();
  const now = useQuery({
    queryKey: rulesKey(project, kind),
    queryFn: () => rulesApi(project, kind).show(),
  });
  const also = useQuery({
    queryKey: rulesKey(project, other(kind)),
    queryFn: () => rulesApi(project, other(kind)).show(),
  });
  const list = useQuery({ queryKey: ['schools'], queryFn: schools });

  if (isMissing(now.error)) {
    return <Missing back={`/projects/${project}`} label={words.project.briefing[1]} />;
  }
  const error = now.error ?? list.error;
  const again = () => Promise.all([now.refetch(), list.refetch()]);
  if (error && !(now.data && list.data)) return <Fault error={error} again={again} />;
  if (!now.data || !list.data) return <Loading />;
  const { rules, school, level, newer_rules } = now.data;
  const calls = rulesApi(project, kind);

  /** Makes one change, and says what it did. Gives the refusal, if there was one. */
  async function change(
    work: () => Promise<Rules>,
    say: (after: Rules, diff: Change[]) => News,
    stay = true,
  ) {
    // One after the other, so that a choice made while the last one is saved is not lost.
    const before = line.current;
    let done = () => {};
    line.current = new Promise<void>((next) => {
      done = next;
    });
    await before;
    setBusy(true);
    setProblem('');
    setNews(undefined);
    const key = rulesKey(project, kind);
    const old = store.getQueryData<Rules>(key)?.rules ?? [];
    try {
      const after = await work();
      store.setQueryData(key, after);
      setNews(say(after, changes(old, after.rules)));
      if (!stay) box.current?.focus();
      store.invalidateQueries({ queryKey: rulesKey(project, other(kind)) });
      return undefined;
    } catch (error) {
      if (!(error instanceof Refusal)) throw error;
      return error;
    } finally {
      setBusy(false);
      done();
    }
  }
  const show = (refusal?: Refusal) => refusal && setProblem(refusal.inFull);

  const chosen = school ? schoolChanges(rules) : [];
  const more = school && also.data ? schoolChanges(also.data.rules).length : 0;
  const find = (key: string): Rule | undefined => rules.find((rule) => rule.key === key);
  return (
    <>
      <p className="mb-2">
        <Link href={`/projects/${project}`}>{words.project.briefing[1]}</Link>
      </p>
      <h1>{w.title}</h1>
      <p className="text-dust">{w.line}</p>
      <Brief>{w.help}</Brief>
      {newer_rules && !looking && (
        <section
          aria-label={w.newer.join(', ')}
          className="mb-6 border-l-[3px] border-brass bg-panel p-4"
        >
          <h2>
            <Titled of={w.newer} />
          </h2>
          <p className="mb-3">{w.newerBody}</p>
          <Button
            label={w.accept}
            busy={busy}
            onClick={async () =>
              show(
                await change(
                  calls.accept,
                  (_, diff) => ({ title: w.accepted, changes: diff }),
                  false,
                ),
              )
            }
          />
        </section>
      )}
      <div className="grid gap-x-6 md:grid-cols-2">
        {looking ? (
          <>
            <Told name={w.school}>
              {school ? `${school.name} (${school.short_name})` : w.noSchool}
            </Told>
            <Told name={w.level}>{level ? words.launch.levels[level] : w.noLevel}</Told>
          </>
        ) : (
          <>
            <Choice
              id="school"
              label={<span className="font-semibold">{w.school}</span>}
              hint={w.schoolHint}
              empty={w.noSchool}
              options={Object.fromEntries(
                list.data.map((s) => [s.id, `${s.name} (${s.short_name})`]),
              )}
              value={school?.id ?? ''}
              aria-busy={busy}
              onChange={async (e) => {
                const id = e.target.value || null;
                show(
                  await change(
                    () => calls.choose(id),
                    (after, diff) => ({
                      title: after.school ? w.chosen.school(after.school.name) : w.chosen.none,
                      // The first choice is told in full below, under "What changed".
                      changes: school || !after.school ? diff : undefined,
                    }),
                    false,
                  ),
                );
              }}
            />
            <Choice
              id="level"
              label={<span className="font-semibold">{w.level}</span>}
              hint={w.levelHint}
              empty={w.noLevel}
              options={words.launch.levels}
              value={level ?? ''}
              aria-busy={busy}
              onChange={async (e) => {
                const next = (e.target.value || null) as Rules['level'];
                show(
                  await change(
                    () => calls.setLevel(next),
                    (_, diff) => ({ title: w.levelChosen, changes: diff }),
                    false,
                  ),
                );
              }}
            />
          </>
        )}
        <fieldset className="mb-4">
          <legend className="font-semibold">{w.kind}</legend>
          <div className="flex flex-wrap gap-x-6">
            {(['proposal', 'dissertation'] as const).map((one) => (
              <label key={one} className="flex min-h-12 cursor-pointer items-center gap-3">
                <input
                  type="radio"
                  name="kind"
                  className="size-5 shrink-0 accent-brass"
                  checked={kind === one}
                  onChange={() => {
                    setKind(one);
                    setNews(undefined);
                    window.history.replaceState(null, '', `?kind=${one}`);
                  }}
                />
                {w.kinds[one]}
              </label>
            ))}
          </div>
        </fieldset>
      </div>
      {problem && (
        <p role="alert" className="mb-4 border-l-[3px] border-alert bg-panel p-4">
          {problem}
        </p>
      )}
      <div ref={box} tabIndex={-1} role="status" className="outline-none">
        {news && (
          <div className="mb-4 border-l-[3px] border-clear bg-panel p-4">
            <p className="font-semibold">{news.title}</p>
            {news.changes &&
              (news.changes.length ? (
                <Changes title={w.since} changes={news.changes} />
              ) : (
                <p>{w.nothing}</p>
              ))}
          </div>
        )}
      </div>
      {school && (
        <section aria-label={w.changedTitle.join(', ')} className="mb-4 bg-panel p-4">
          <h2>
            <Titled of={w.changedTitle} />
          </h2>
          {chosen.length ? (
            <Changes
              title={w.changed(school.short_name, chosen.length, w.kinds[kind])}
              changes={chosen}
            />
          ) : (
            <p>{w.same(school.short_name, w.kinds[kind])}</p>
          )}
          {more > 0 && <p className="mt-2 text-dust">{w.otherKind(more, w.kinds[other(kind)])}</p>}
          {noPageRules(rules) && (
            <p className="mt-3 border-l-[3px] border-brass pl-3">{w.noFormat(school.short_name)}</p>
          )}
        </section>
      )}
      {Object.entries(GROUPS).map(([group, keys]) => (
        <section key={group} className="mt-8">
          <h2>{w.groups[group as keyof typeof GROUPS]}</h2>
          <ul className="mt-2 border-t border-raised">
            {keys.map((key) => (
              <OneRule
                key={`${kind}/${key}`}
                name={key}
                rule={find(key)}
                school={school?.short_name}
                elsewhere={also.data && schoolStates(also.data.rules, key)}
                kind={kind}
                calls={calls}
                change={looking ? undefined : change}
              />
            ))}
          </ul>
        </section>
      ))}
    </>
  );
}

const Told = ({ name, children }: { name: string; children: string }) => (
  <p className="mb-4">
    <span className="block font-semibold">{name}</span>
    {children}
  </p>
);

export type ChangeRules = (
  work: () => Promise<Rules>,
  say: (after: Rules, diff: Change[]) => News,
) => Promise<Refusal | undefined>;
