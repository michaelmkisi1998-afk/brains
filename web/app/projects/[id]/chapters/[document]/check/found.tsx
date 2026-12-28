'use client';

import { type FormEvent, useState } from 'react';
import { Button } from '@/components/button';
import { Choice, Field } from '@/components/form';
import type { Line } from '@/lib/documents';
import { words } from '@/lib/words';

const w = words.check;
export const LEVELS = Object.fromEntries([1, 2, 3, 4, 5, 6].map((n) => [n, w.level(n)]));

export type Fixes = {
  correct: (line: Line) => Promise<boolean>;
  edit: (line: Line, heading: string, level: number) => Promise<boolean>;
  not: (line: Line) => Promise<boolean>;
};

/** Every heading that was found. Those BRAINS is unsure of come first. */
export function Found({
  sections,
  chosen,
  choose,
  fixes,
  busy,
}: {
  sections: Line[];
  chosen?: string;
  choose: (id: string) => void;
  /** Nothing when somebody only looks. */
  fixes?: Fixes;
  busy: boolean;
}) {
  const ordered = [...sections.filter((s) => s.unsure), ...sections.filter((s) => !s.unsure)];
  return (
    <ul className="border-t border-raised">
      {ordered.map((line) => (
        <li key={line.id} className="border-b border-raised">
          <button
            type="button"
            aria-expanded={chosen === line.id}
            onClick={() => choose(line.id)}
            className="block min-h-12 w-full cursor-pointer border-l-[3px] border-transparent px-3 py-2 text-left hover:bg-panel aria-expanded:border-brass aria-expanded:bg-raised"
          >
            <span className="block font-semibold">{line.heading || words.paper.noHeading}</span>
            {line.unsure && (
              <span className="block text-small text-brass">
                <span aria-hidden="true">▲ </span>
                {words.unsure}
              </span>
            )}
            <span className="block text-small text-dust">
              {w.level(line.level)}
              {line.source_page && `, ${w.pageShort(line.source_page)}`}
            </span>
          </button>
          {fixes && chosen === line.id && (
            <Tools
              key={line.row_version}
              line={line}
              first={line.id === sections[0]?.id}
              fixes={fixes}
              busy={busy}
            />
          )}
        </li>
      ))}
    </ul>
  );
}

function Tools({
  line,
  first,
  fixes,
  busy,
}: {
  line: Line;
  /** There is nothing above the first one that its words could go back into. */
  first: boolean;
  fixes: Fixes;
  busy: boolean;
}) {
  const [editing, setEditing] = useState(false);
  if (editing)
    return <Edit line={line} busy={busy} save={fixes.edit} close={() => setEditing(false)} />;
  return (
    <div className="bg-raised px-3 pt-1 pb-3">
      <div className="flex flex-wrap gap-2">
        {line.unsure && (
          <Button label={w.correct} kind="quiet" busy={busy} onClick={() => fixes.correct(line)} />
        )}
        <Button label={w.edit} kind="quiet" busy={busy} onClick={() => setEditing(true)} />
        {!first && (
          <Button
            label={w.not}
            kind="quiet"
            busy={busy}
            aria-describedby="not-hint"
            onClick={() => fixes.not(line)}
          />
        )}
      </div>
      {!first && (
        <p id="not-hint" className="mt-2 text-small text-dust">
          {w.not}: {w.notHint}
        </p>
      )}
    </div>
  );
}

function Edit({
  line,
  busy,
  save,
  close,
}: {
  line: Line;
  busy: boolean;
  save: Fixes['edit'];
  close: () => void;
}) {
  const [heading, setHeading] = useState(line.heading);
  const [level, setLevel] = useState(line.level);
  const [error, setError] = useState<string>();
  async function send(event: FormEvent) {
    event.preventDefault();
    if (!heading.trim() && line.heading) return setError(w.noHeading);
    if (await save(line, heading.trim(), level)) close();
  }
  return (
    <form noValidate onSubmit={send} className="bg-raised px-3 pt-1 pb-3">
      <Field
        id="heading"
        label={w.heading}
        maxLength={500}
        autoFocus
        value={heading}
        onChange={(e) => {
          setHeading(e.target.value);
          setError(undefined);
        }}
        error={error}
      />
      <Choice
        id="level"
        label={w.levelLabel}
        hint={w.levelHint}
        options={LEVELS}
        value={level}
        onChange={(e) => setLevel(Number(e.target.value))}
      />
      <div className="flex flex-wrap gap-2">
        <Button type="submit" label={w.save} kind="quiet" busy={busy} />
        <Button label={w.cancel} kind="quiet" onClick={close} />
      </div>
    </form>
  );
}
