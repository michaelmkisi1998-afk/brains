'use client';

import { useQueryClient } from '@tanstack/react-query';
import { useEffect, useRef, useState } from 'react';
import { Button, Titled } from '@/components/button';
import { type Place, placeName } from '@/components/documents';
import { Area, Choice, type Errors, Field, Problems, useSend } from '@/components/form';
import { ordersApi, ordersKey } from '@/lib/orders';
import { sameKey } from '@/lib/repeat';
import { words } from '@/lib/words';

const w = words.orders;
type Draft = { id: number; text: string; section: string };

/** Pasted first, then taken apart, then checked by the researcher. Only then is it saved. */
export function AddComments({
  project,
  places,
  many,
  done,
  close,
}: {
  project: string;
  places: Place[];
  many: boolean;
  done: (n: number) => void;
  close: () => void;
}) {
  const [pasted, setPasted] = useState('');
  const [drafts, setDrafts] = useState<Draft[]>();
  const next = useRef(0);
  const draft = (text: string): Draft => ({ id: next.current++, text, section: '' });
  const box = useRef<HTMLDivElement>(null);
  const checking = !!drafts;
  // biome-ignore lint/correctness/useExhaustiveDependencies: each of the two steps takes the focus.
  useEffect(() => box.current?.querySelector('textarea')?.focus(), [checking]);
  const paste = useSend(
    () => (pasted.trim() ? ({} as Errors) : { pasted: w.paste.none }),
    async () => {
      const found = await ordersApi(project).separate(pasted);
      setDrafts((found.length ? found : [pasted.trim()]).map(draft));
    },
  );
  return (
    <div ref={box} className="mb-8 border-t-[3px] border-brass bg-panel p-4 sm:p-6">
      {drafts ? (
        <Check
          project={project}
          drafts={drafts}
          change={setDrafts}
          draft={draft}
          places={places}
          many={many}
          done={done}
          back={() => setDrafts(undefined)}
        />
      ) : (
        <form noValidate onSubmit={paste.submit}>
          <h2 className="mb-3">
            <Titled of={w.paste.title} />
          </h2>
          <Problems form={paste} />
          <Area
            id="pasted"
            label={w.paste.label}
            hint={w.paste.hint}
            rows={8}
            maxLength={100_000}
            value={pasted}
            onChange={(e) => setPasted(e.target.value)}
            error={paste.errors.pasted}
          />
          <div className="flex flex-wrap gap-2">
            <Button type="submit" label={w.paste.next} busy={paste.busy} />
            <Button label={w.paste.cancel} kind="quiet" onClick={close} />
          </div>
        </form>
      )}
    </div>
  );
}

function Check({
  project,
  drafts,
  change,
  draft,
  places,
  many,
  done,
  back,
}: {
  project: string;
  drafts: Draft[];
  change: (drafts: Draft[]) => void;
  draft: (text: string) => Draft;
  places: Place[];
  many: boolean;
  done: (n: number) => void;
  back: () => void;
}) {
  const [date, setDate] = useState('');
  const [key] = useState(sameKey);
  const store = useQueryClient();
  const form = useSend(
    () =>
      Object.fromEntries(
        drafts.flatMap(({ id, text }, n) =>
          text.trim() ? [] : [[`comment-${id}`, w.check.empty(n + 1)]],
        ),
      ),
    async () => {
      const items = drafts.map(({ text, section }) => ({
        comment: text.trim(),
        section_id: section || null,
        received_on: date || null,
      }));
      store.setQueryData(ordersKey(project), await ordersApi(project).add(items, key(items)));
      done(items.length);
    },
  );
  const put = (id: number, more: Partial<Draft>) =>
    change(drafts.map((one) => (one.id === id ? { ...one, ...more } : one)));
  const join = (n: number) =>
    change(
      drafts.flatMap((one, at) => {
        if (at === n) return [];
        const below = at === n - 1 ? drafts[n] : undefined;
        return [
          below
            ? {
                ...one,
                text: `${one.text} ${below.text}`.trim(),
                section: one.section || below.section,
              }
            : one,
        ];
      }),
    );
  const sections = Object.fromEntries(places.map((one) => [one.id, placeName(one, many)]));
  return (
    <form noValidate onSubmit={form.submit}>
      <h2>
        <Titled of={w.check.title} />
      </h2>
      <p role="status" className="mb-4">
        {w.check.line(drafts.length)}
      </p>
      <Problems form={form} />
      <div className="max-w-xs">
        <Field
          id="received"
          type="date"
          label={w.check.date}
          plain={words.optional}
          value={date}
          onChange={(e) => setDate(e.target.value)}
        />
      </div>
      <ol>
        {drafts.map(({ id, text, section }, n) => (
          <li key={id} className="mb-4 border-l-[3px] border-line pl-4">
            <Area
              id={`comment-${id}`}
              label={w.check.comment(n + 1)}
              maxLength={5000}
              value={text}
              onChange={(e) => put(id, { text: e.target.value })}
              error={form.errors[`comment-${id}`]}
            />
            {places.length > 0 && (
              <Choice
                id={`section-${id}`}
                label={
                  <span className="font-semibold">
                    {w.check.section}
                    <span className="sr-only">, {w.check.comment(n + 1)}</span>
                  </span>
                }
                empty={w.check.anySection}
                options={sections}
                value={section}
                onChange={(e) => put(id, { section: e.target.value })}
              />
            )}
            <div className="flex flex-wrap gap-2">
              {n > 0 && (
                <Button
                  kind="quiet"
                  label={w.check.join}
                  aria-label={`${w.check.join}: ${w.check.comment(n + 1)}`}
                  onClick={() => join(n)}
                />
              )}
              {drafts.length > 1 && (
                <Button
                  kind="quiet"
                  label={w.check.drop}
                  aria-label={`${w.check.drop}: ${w.check.comment(n + 1)}`}
                  onClick={() => change(drafts.filter((one) => one.id !== id))}
                />
              )}
            </div>
          </li>
        ))}
      </ol>
      <Button
        kind="quiet"
        label={w.check.more}
        className="mb-6"
        onClick={() => change([...drafts, draft('')])}
      />
      <div className="flex flex-wrap gap-2">
        <Button type="submit" label={w.check.save(drafts.length)} busy={form.busy} />
        <Button label={w.check.back} kind="quiet" onClick={back} />
      </div>
    </form>
  );
}
