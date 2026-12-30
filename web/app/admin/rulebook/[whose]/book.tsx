'use client';

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import Link from 'next/link';
import { useState } from 'react';
import { Notice } from '@/components/area-head';
import { Button, Titled } from '@/components/button';
import { useMe } from '@/components/frame';
import { Fault, isMissing, Loading, Missing } from '@/components/states';
import { Refusal } from '@/lib/api';
import {
  type Book,
  bookApi,
  bookKey,
  booksKey,
  faultIn,
  placeOf,
  type RuleChange,
  titleOf,
  type Written,
  withRule,
} from '@/lib/rulebook';
import { showValue } from '@/lib/rules';
import { showDate, showTime, words } from '@/lib/words';
import { Confirm } from '../../confirm';
import { useSaid, useTitle } from '../../parts';
import { RuleForm } from './rule-form';

const w = words.rulebook;

export function OneBook({ whose }: { whose: string }) {
  const { data, error, refetch } = useQuery({
    queryKey: bookKey(whose),
    queryFn: bookApi(whose).show,
  });
  if (isMissing(error)) return <Missing back="/admin/rulebook" label={w.back} />;
  if (!data) return error ? <Fault error={error} again={refetch} /> : <Loading />;
  return <Shown whose={whose} book={data} refresh={refetch} />;
}

function Shown({
  whose,
  book,
  refresh,
}: {
  whose: string;
  book: Book;
  refresh: () => Promise<unknown>;
}) {
  const { data: me } = useMe();
  const { say, shown } = useSaid();
  const store = useQueryClient();
  const calls = bookApi(whose);
  const [editing, setEditing] = useState<string>();
  const [asking, setAsking] = useState<'drop' | 'publish'>();
  const name = book.school ? book.school.name : w.common;
  useTitle(name);
  const { draft } = book;
  const older = book.versions.filter((one) => one.version !== book.version);

  async function put(next: Book) {
    store.setQueryData(bookKey(whose), next);
    await store.invalidateQueries({ queryKey: booksKey, exact: true });
  }
  /** Every change saves the whole draft, and is refused if somebody else saved one since. */
  const save = async (rules: Written[]) => {
    try {
      await put(await calls.save(rules, draft?.id ?? null));
    } catch (problem) {
      if (problem instanceof Refusal && problem.type === 'draft_changed') await refresh();
      throw problem;
    }
  };
  const act = useMutation({
    mutationFn: async ({ run }: { run: () => Promise<void>; done: string }) => run(),
    onSuccess: (_, { done }) => {
      setAsking(undefined);
      say(done);
    },
  });
  const rules = draft?.rules ?? book.rules;
  const close = () => setEditing(undefined);
  const form = (old?: Written) => (
    <RuleForm
      old={old}
      taken={rules.filter((one) => one !== old).map(placeOf)}
      proof={!!book.school}
      close={close}
      save={async (rule) => {
        await save(withRule(rules, rule, old));
        close();
        say(w.saved);
      }}
    />
  );
  return (
    <>
      <p>
        <Link href="/admin/rulebook" className="inline-flex min-h-12 items-center">
          {w.back}
        </Link>
      </p>
      <header className="mb-6">
        <h1>{name}</h1>
        <p className="text-dust">
          {book.version ? w.version(book.version) : w.noVersion}
          {book.version && '.'} {w.projects(book.projects)}
        </p>
        {!book.school && <p>{w.commonLine}</p>}
      </header>
      {shown}
      {act.error instanceof Refusal && (
        <p role="alert" className="mb-4 text-alert">
          {act.error.inFull}
        </p>
      )}
      {draft ? (
        <section aria-labelledby="draft">
          <h2 id="draft">
            <Titled of={w.draft} />
          </h2>
          <p className="my-3 max-w-prose">{w.draftHelp}</p>
          {draft.faults.length > 0 && (
            <Notice>
              <p className="font-semibold">{w.faults}</p>
              <ul className="list-disc pl-6">
                {draft.faults.map((one) => (
                  <li key={one}>{faultIn(one)}</li>
                ))}
              </ul>
            </Notice>
          )}
          {draft.changes.length > 0 && <Changes changes={draft.changes} />}
          <RuleList
            rules={draft.rules}
            editing={editing}
            form={form}
            edit={setEditing}
            take={(rule) =>
              act.mutate({
                run: () => save(draft.rules.filter((one) => one !== rule)),
                done: w.saved,
              })
            }
          />
          {editing === 'new' ? (
            form()
          ) : (
            <Button
              kind="quiet"
              label={w.addRule}
              className="mt-4"
              onClick={() => setEditing('new')}
            />
          )}
          <div className="mt-8">
            {asking === 'drop' ? (
              <>
                <p className="mb-2">{w.dropAsk}</p>
                <div className="flex flex-wrap gap-2">
                  <Button
                    kind="quiet"
                    label={w.keep}
                    autoFocus
                    onClick={() => setAsking(undefined)}
                  />
                  <Button
                    kind="danger"
                    label={w.dropYes}
                    busy={act.isPending}
                    onClick={() =>
                      act.mutate({
                        run: async () => put(await calls.drop(draft.id)),
                        done: w.dropped,
                      })
                    }
                  />
                </div>
              </>
            ) : (
              <div className="flex flex-wrap gap-2">
                {me?.is_owner && !draft.faults.length && (
                  <Button label={w.publish} onClick={() => setAsking('publish')} />
                )}
                <Button kind="quiet" label={w.drop} onClick={() => setAsking('drop')} />
              </div>
            )}
            {!me?.is_owner && <p className="mt-3">{words.hq.ownerOnly}</p>}
          </div>
        </section>
      ) : (
        <Button
          label={w.start}
          busy={act.isPending}
          onClick={() => act.mutate({ run: () => save(book.rules), done: w.saved })}
        />
      )}
      <section className="mt-10">
        <h2>
          <Titled of={w.inUse} />
        </h2>
        <RuleList rules={book.rules} />
      </section>
      {older.length > 0 && (
        <section className="mt-10">
          <h2>
            <Titled of={w.versions} />
          </h2>
          <ul>
            {older.map((one) => (
              <li
                key={one.id}
                className="flex flex-wrap items-center justify-between gap-x-6 gap-y-2 border-b border-raised py-2"
              >
                <p>
                  {w.version(one.version)}{' '}
                  <span className="text-small text-dust">{showTime(one.published_at)}</span>
                </p>
                {!draft && (
                  <Button
                    kind="quiet"
                    label={w.copy}
                    aria-label={`${w.copy}: ${w.version(one.version)}`}
                    busy={act.isPending}
                    onClick={() =>
                      act.mutate({
                        run: async () => save((await calls.version(one.id)).rules),
                        done: w.copied,
                      })
                    }
                  />
                )}
              </li>
            ))}
          </ul>
        </section>
      )}
      {draft && asking === 'publish' && (
        <Confirm
          title={w.publishTitle}
          body={w.publishBody(book.projects)}
          button={w.publish}
          send={async (code) => put(await calls.publish(draft.id, code))}
          done={() => say(w.published)}
          close={() => setAsking(undefined)}
        />
      )}
    </>
  );
}

function Changes({ changes }: { changes: RuleChange[] }) {
  return (
    <section className="my-6">
      <h3>
        <Titled of={w.changes} />
      </h3>
      <ul>
        {changes.map((one) => {
          const [before, after] = [one.old, one.new].map((rule) =>
            rule ? showValue(one.key, rule.value) : w.nothing,
          );
          const same = JSON.stringify(one.old?.value) === JSON.stringify(one.new?.value);
          return (
            <li key={placeOf(one)} className="border-b border-raised py-2">
              <p className="font-semibold">{titleOf(one)}</p>
              {same ? (
                <p>{w.proofOnly}</p>
              ) : (
                <>
                  <p>
                    <span className="text-dust">{w.before}: </span>
                    {before}
                  </p>
                  <p>
                    <span className="text-dust">{w.after}: </span>
                    {after}
                  </p>
                </>
              )}
            </li>
          );
        })}
      </ul>
    </section>
  );
}

function RuleList({
  rules,
  editing,
  form,
  edit,
  take,
}: {
  rules: Written[];
  editing?: string;
  form?: (rule: Written) => React.ReactNode;
  edit?: (place: string) => void;
  take?: (rule: Written) => void;
}) {
  if (!rules.length) return <p className="mt-2">{w.noRules}</p>;
  return (
    <ul className="mt-2 border-t border-raised">
      {rules.map((rule) => {
        const [place, title] = [placeOf(rule), titleOf(rule)];
        if (form && editing === place) return <li key={place}>{form(rule)}</li>;
        const proof = [
          rule.source_page,
          rule.document_year && words.rules.year(rule.document_year),
          words.rules.checked(showDate(rule.checked_on)),
        ].filter(Boolean);
        return (
          <li
            key={place}
            className="flex flex-wrap items-start justify-between gap-x-6 gap-y-2 border-b border-raised py-3"
          >
            <div className="min-w-0 flex-1 basis-60">
              <h3>
                {title}: <span className="font-semibold">{showValue(rule.key, rule.value)}</span>
              </h3>
              {rule.source_words && (
                <blockquote className="max-w-prose whitespace-pre-line text-small">
                  “{rule.source_words}”
                </blockquote>
              )}
              <p className="text-small text-dust">{proof.join(' · ')}</p>
              {rule.source_url && (
                <a
                  href={rule.source_url}
                  target="_blank"
                  rel="noopener noreferrer"
                  aria-label={`${words.rules.open}: ${title} (${words.rules.newTab})`}
                  className="inline-flex min-h-12 items-center text-small"
                >
                  {words.rules.open} ({words.rules.newTab})
                </a>
              )}
            </div>
            {edit && take && (
              <div className="flex flex-wrap gap-2">
                <Button
                  kind="quiet"
                  label={w.edit}
                  aria-label={`${w.edit}: ${title}`}
                  onClick={() => edit(place)}
                />
                <Button
                  kind="quiet"
                  label={w.take}
                  aria-label={`${w.take}: ${title}`}
                  onClick={() => take(rule)}
                />
              </div>
            )}
          </li>
        );
      })}
    </ul>
  );
}
