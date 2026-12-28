'use client';

import { useRef, useState } from 'react';
import { Button } from '@/components/button';
import { Refusal } from '@/lib/api';
import {
  linkOf,
  type Mark,
  nameOf,
  type Rule,
  type RuleKind,
  type rulesApi,
  showValue,
} from '@/lib/rules';
import { showDate, words } from '@/lib/words';
import type { ChangeRules } from './engagement';
import { OwnRule } from './own-rule';

const w = words.rules;
const SIGN = { common: '○', school: '■', own: '◆' };

/** One rule: its value, whose it is, and the words it was read from. */
export function OneRule({
  name: key,
  rule,
  school = '',
  elsewhere = false,
  kind,
  calls,
  change,
}: {
  name: string;
  rule?: Rule;
  school?: string;
  /** The school states this for the other kind of document. */
  elsewhere?: boolean;
  kind: RuleKind;
  calls: ReturnType<typeof rulesApi>;
  /** Nothing when somebody only looks. */
  change?: ChangeRules;
}) {
  const [editing, setEditing] = useState(false);
  const [problem, setProblem] = useState('');
  const title = useRef<HTMLHeadingElement>(null);
  const name = nameOf(key);
  const value = showValue(key, rule?.value);
  const whose = (one: Rule) =>
    one.source === 'school' ? w.source.school(school) : w.source[one.source];
  const own = rule?.source === 'own';
  const replaced = rule?.replaces;
  const read = own ? replaced : rule;

  async function remove() {
    if (!change) return;
    setProblem('');
    const refusal = await change(
      // The server does not say which documents an own rule is for, so the closest is tried first.
      () =>
        calls.removeOwn(key, kind).catch((error) => {
          if (error instanceof Refusal && error.status === 404) return calls.removeOwn(key, 'all');
          throw error;
        }),
      () => ({ title: w.own.removed(name) }),
    );
    if (refusal) setProblem(refusal.inFull);
    else title.current?.focus(); // The button that was pressed is gone.
  }

  return (
    <li className="border-b border-raised py-3">
      <div className="flex flex-wrap items-start justify-between gap-x-6 gap-y-2">
        <div className="min-w-0 flex-1 basis-60">
          <h3 ref={title} tabIndex={-1}>
            {name}: <span className="font-semibold">{value}</span>
          </h3>
          {rule && (
            <p className="text-small text-dust">
              <span aria-hidden="true">{SIGN[rule.source]} </span>
              {whose(rule)}
            </p>
          )}
          {own && rule.reason && <p className="text-small">{w.reason(rule.reason)}</p>}
          {replaced && replaced.value !== rule?.value && (
            <p className="text-small text-dust">
              {w.instead(showValue(key, replaced.value), whose(replaced).toLowerCase())}
            </p>
          )}
          {school && read?.source !== 'school' && (
            <p className="text-small text-dust">
              {elsewhere
                ? w.onlyOther(school, w.kinds[kind === 'proposal' ? 'dissertation' : 'proposal'])
                : w.unstated(school)}
            </p>
          )}
          {key === 'mark_sheet' && rule && <MarkSheet marks={rule.value as Mark[]} />}
          {read && (read.source_words || linkOf(read)) && <Origin name={name} rule={read} />}
          {problem && (
            <p role="alert" className="mt-2 text-alert">
              {problem}
            </p>
          )}
        </div>
        {change && !editing && (
          <div className="flex flex-wrap gap-2">
            <Button
              kind="quiet"
              label={own ? w.own.change : w.own.set}
              aria-label={`${own ? w.own.change : w.own.set}: ${name}`}
              onClick={() => setEditing(true)}
            />
            {own && (
              <Button
                kind="quiet"
                label={w.own.remove}
                aria-label={`${w.own.remove}: ${name}`}
                onClick={remove}
              />
            )}
          </div>
        )}
      </div>
      {change && editing && (
        <OwnRule
          name={key}
          rule={rule}
          kind={kind}
          close={() => {
            setEditing(false);
            title.current?.focus();
          }}
          save={(body) =>
            change(
              () => calls.setOwn(key, body),
              () => ({ title: w.own.saved(name, showValue(key, body.value)) }),
            )
          }
        />
      )}
    </li>
  );
}

function Origin({ name, rule }: { name: string; rule: Rule }) {
  const link = linkOf(rule);
  return (
    <details className="mt-1">
      <summary
        aria-label={`${w.where}: ${name}`}
        className="flex min-h-12 w-fit cursor-pointer items-center text-small text-intel underline"
      >
        {w.where}
      </summary>
      <div className="max-w-prose border-l-[3px] border-intel pl-3 text-small">
        {rule.source_words && (
          <figure>
            <figcaption className="text-dust">{w.exact}</figcaption>
            <blockquote className="my-1 whitespace-pre-line">“{rule.source_words}”</blockquote>
          </figure>
        )}
        {link && (
          <>
            {rule.source_page && <p>{w.page(rule.source_page)}</p>}
            {rule.document_year && <p>{w.year(rule.document_year)}</p>}
            {rule.checked_on && <p>{w.checked(showDate(rule.checked_on))}</p>}
            <p>
              <a
                href={link}
                target="_blank"
                rel="noopener noreferrer"
                className="inline-flex min-h-12 items-center"
              >
                {w.open} ({w.newTab})
              </a>
            </p>
          </>
        )}
      </div>
    </details>
  );
}

function MarkSheet({ marks }: { marks: Mark[] }) {
  return (
    <ul className="mt-1 max-w-prose text-small">
      {marks.map(({ part, marks: n }) => (
        <li key={part} className="flex justify-between gap-4 border-b border-raised py-1">
          <span>{part}</span>
          <span className="tabular-nums">{n}</span>
        </li>
      ))}
    </ul>
  );
}
