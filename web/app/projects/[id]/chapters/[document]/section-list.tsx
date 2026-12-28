'use client';

import { useState } from 'react';
import { Button } from '@/components/button';
import { Choice, type Errors, Field, Problems, useSend } from '@/components/form';
import { Refusal } from '@/lib/api';
import type { DocumentApi, Line } from '@/lib/documents';
import { sameKey } from '@/lib/repeat';
import { words } from '@/lib/words';
import { LEVELS } from './check/found';
import type { Savers } from './use-savers';

const w = words.sections;

const name = (one?: Line) => one?.heading || words.paper.noHeading;

export function SectionLinks({
  sections,
  chosen,
  choose,
  unsent,
}: {
  sections: Line[];
  chosen?: string;
  choose: (id: string) => void;
  unsent?: (id: string) => boolean;
}) {
  return (
    <ol className="max-h-64 overflow-y-auto border-y border-raised lg:max-h-[55dvh]">
      {sections.map((each) => (
        <li key={each.id}>
          <button
            type="button"
            aria-current={each.id === chosen ? 'true' : undefined}
            onClick={() => choose(each.id)}
            style={{ paddingInlineStart: `${0.75 + (each.level - 1) * 0.75}rem` }}
            className="block min-h-12 w-full cursor-pointer border-l-[3px] border-transparent py-2 pr-2 text-left hover:bg-panel aria-[current]:border-brass aria-[current]:bg-raised"
          >
            {name(each)}
            {unsent?.(each.id) && (
              <span className="block text-small text-brass">{words.editor.unsent}</span>
            )}
          </button>
        </li>
      ))}
    </ol>
  );
}

/** Every section, with the tools to add, move and remove the one that is open. */
export function SectionList({
  sections,
  chosen,
  choose,
  savers,
  calls,
  refresh,
  say,
}: {
  sections: Line[];
  chosen?: string;
  choose: (id: string) => void;
  savers: Savers;
  calls: DocumentApi;
  refresh: () => Promise<void>;
  say: (text: string) => void;
}) {
  // On a phone the paper comes first, so the list starts folded.
  const [wide] = useState(() => window.matchMedia('(min-width: 64rem)').matches);
  const [adding, setAdding] = useState(false);
  const [busy, setBusy] = useState(false);
  const [removed, setRemoved] = useState<{ version: string; id: string }>();
  const at = sections.findIndex((line) => line.id === chosen);
  const line = sections[at];
  async function run(work: () => Promise<string>) {
    if (busy) return;
    setBusy(true);
    setRemoved(undefined);
    let said: string;
    try {
      said = await work();
    } catch (error) {
      if (!(error instanceof Refusal)) throw error;
      said = error.status === 412 ? w.changed : error.inFull;
    }
    await refresh();
    say(said);
    setBusy(false);
  }
  /** Sends the text first, and gives the version that this page has seen. */
  async function seen(one: Line) {
    const saver = savers.get(one.id);
    if (!saver) return one.row_version;
    await saver.sync();
    if (saver.dirty) throw new Refusal('', 409, w.unsent, '', '');
    return saver.version;
  }
  const move = (one: Line, to: number) =>
    run(async () => {
      const rest = sections.filter((each) => each !== one);
      await calls.move(one.id, await seen(one), rest[to - 1]?.id ?? null);
      return w.moved(name(one), to + 1, sections.length);
    });
  const remove = (one: Line) =>
    run(async () => {
      await calls.remove(one.id, await seen(one));
      const [before] = await calls.versions().catch(() => []);
      await savers.forget(one.id);
      const next = sections[at + 1] ?? sections[at - 1];
      if (next) choose(next.id);
      if (before) setRemoved({ version: before.id, id: one.id });
      return w.removed(name(one));
    });
  const undo = ({ version, id }: { version: string; id: string }) =>
    run(async () => {
      if (!(await savers.saveAll())) return words.versions.unsent;
      await calls.bringBack(version);
      choose(id);
      return '';
    });

  return (
    <nav aria-label={words.editor.sections} className="min-w-0">
      <details open={wide} className="group lg:sticky lg:top-4">
        <summary className="flex min-h-12 cursor-pointer items-center gap-2 font-label text-label font-semibold uppercase">
          <span aria-hidden="true" className="group-open:rotate-90">
            ▸
          </span>
          {words.editor.sections}
        </summary>
        <SectionLinks
          sections={sections}
          chosen={chosen}
          choose={choose}
          unsent={(id) => !!savers.get(id)?.dirty}
        />
        {removed && (
          <Button label={w.undo} kind="quiet" onClick={() => undo(removed)} className="mt-2" />
        )}
        {adding ? (
          <div className="mt-3 bg-panel p-3">
            <AddSection
              calls={calls}
              level={line?.level ?? 1}
              after={line?.id ?? null}
              hint={line && w.addAfter(name(line))}
              close={() => setAdding(false)}
              done={async (id) => {
                setAdding(false);
                await refresh();
                choose(id);
              }}
            />
          </div>
        ) : (
          <div className="mt-2 flex flex-wrap gap-2">
            <Button label={w.add} kind="quiet" onClick={() => setAdding(true)} />
            {line && at > 0 && (
              <Button label={w.up} kind="quiet" busy={busy} onClick={() => move(line, at - 1)} />
            )}
            {line && at < sections.length - 1 && (
              <Button label={w.down} kind="quiet" busy={busy} onClick={() => move(line, at + 1)} />
            )}
            {line && (
              <Button label={w.remove} kind="quiet" busy={busy} onClick={() => remove(line)} />
            )}
          </div>
        )}
      </details>
    </nav>
  );
}

export function AddSection({
  calls,
  level: first,
  after,
  hint,
  close,
  done,
}: {
  calls: DocumentApi;
  level: number;
  after: string | null;
  hint?: string;
  close?: () => void;
  done: (id: string) => Promise<void>;
}) {
  const [heading, setHeading] = useState('');
  const [level, setLevel] = useState(first);
  const [keyFor] = useState(sameKey);
  const form = useSend(
    () => (heading.trim() ? ({} as Errors) : { 'new-heading': words.check.noHeading }),
    async () => {
      const name = heading.trim();
      const { id } = await calls.add(name, level, after, keyFor(name, level, after));
      await done(id);
    },
  );
  return (
    <form noValidate onSubmit={form.submit}>
      <Problems form={form} />
      <Field
        id="new-heading"
        label={w.name}
        hint={hint}
        maxLength={500}
        autoFocus={!!close}
        value={heading}
        onChange={(e) => setHeading(e.target.value)}
        error={form.errors['new-heading']}
      />
      <Choice
        id="new-level"
        label={words.check.levelLabel}
        hint={words.check.levelHint}
        options={LEVELS}
        value={level}
        onChange={(e) => setLevel(Number(e.target.value))}
      />
      <div className="flex flex-wrap gap-2">
        <Button type="submit" label={w.save} kind={close ? 'quiet' : 'main'} busy={form.busy} />
        {close && <Button label={w.cancel} kind="quiet" onClick={close} />}
      </div>
    </form>
  );
}
