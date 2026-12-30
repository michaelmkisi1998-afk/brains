'use client';

import { useMemo, useState } from 'react';
import { Button, Titled } from '@/components/button';
import { Area, type Errors, Problems, useSend } from '@/components/form';
import type { Block, Paragraph } from '@/lib/blocks';
import { blocksIn, type Change, nowIn, rewrite, textIn } from '@/lib/solutions';
import { compare } from '@/lib/word-diff';
import { words } from '@/lib/words';

const w = words.solution.editor;
type Texts = Record<string, Record<number, string>>;

const plain = (block: Block) => (block as Paragraph).runs.map((run) => run.text).join('');

/** The new text, paragraph by paragraph. Tables and pictures stay as they are. */
export function Editor({
  changes,
  save,
  close,
}: {
  changes: Change[];
  save: (change: string, after: Record<string, unknown>) => Promise<void>;
  close: (saved: boolean) => void;
}) {
  const [texts, setTexts] = useState<Texts>({});
  const [every, setEvery] = useState(false);
  const open = useMemo(
    () =>
      changes.map((change) => {
        const now = nowIn(change);
        const single = textIn(now);
        if (single !== undefined)
          return { change, now, fields: [{ at: 0, text: single, main: true }] };
        const blocks = blocksIn(now);
        const { changed } = compare(blocksIn(change.before), blocks).after;
        const fields = blocks.flatMap((block, at) =>
          block.kind === 'paragraph' ? [{ at, text: plain(block), main: !!changed[at] }] : [],
        );
        return { change, now, fields };
      }),
    [changes],
  );
  const typed = (id: string, at: number, text: string) => texts[id]?.[at] ?? text;
  const form = useSend(
    () => {
      const errors: Errors = {};
      for (const { change, fields } of open) {
        const [first] = fields;
        const all = fields.every(({ at, text }) => !typed(change.id, at, text).trim());
        if (first && all && textIn(change.after) !== undefined) {
          errors[`text-${change.id}-0`] = w.empty;
        }
      }
      return errors;
    },
    async () => {
      for (const { change, now, fields } of open) {
        const different = fields.filter(({ at, text }) => typed(change.id, at, text) !== text);
        if (!different.length) continue;
        await save(
          change.id,
          rewrite(
            now,
            Object.fromEntries(different.map(({ at, text }) => [at, typed(change.id, at, text)])),
          ),
        );
      }
      close(true);
    },
  );
  const more = open.some(({ fields }) => fields.some((field) => !field.main));
  return (
    <form
      noValidate
      onSubmit={form.submit}
      aria-label={w.title.join(', ')}
      onKeyDown={(e) => {
        // Escape never throws away what was typed.
        if (e.key === 'Escape' && !Object.keys(texts).length) close(false);
      }}
      className="mt-4 max-w-4xl bg-panel p-4 sm:p-6"
    >
      <h2>
        <Titled of={w.title} />
      </h2>
      <p className="mb-4 max-w-prose">{w.hint}</p>
      <Problems form={form} />
      {open.map(({ change, fields }) => (
        <fieldset key={change.id} className="mb-4 min-w-0">
          <legend className="mb-2 font-semibold">{change.name || words.paper.noHeading}</legend>
          {fields
            .filter((field) => every || field.main)
            .map(({ at, text }) => {
              const id = `text-${change.id}-${at}`;
              return (
                <Area
                  key={at}
                  id={id}
                  label={fields.length > 1 ? w.paragraph(at + 1) : w.text}
                  value={typed(change.id, at, text)}
                  error={form.errors[id]}
                  onChange={(e) =>
                    setTexts({
                      ...texts,
                      [change.id]: { ...texts[change.id], [at]: e.target.value },
                    })
                  }
                />
              );
            })}
        </fieldset>
      ))}
      {more && !every && (
        <Button label={w.rest} kind="quiet" className="mb-4" onClick={() => setEvery(true)} />
      )}
      <div className="flex flex-wrap gap-2">
        <Button type="submit" label={w.save} busy={form.busy} />
        <Button label={w.cancel} kind="quiet" onClick={() => close(false)} />
      </div>
    </form>
  );
}
