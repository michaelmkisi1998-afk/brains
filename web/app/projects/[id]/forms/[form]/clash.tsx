'use client';

import { type ReactNode, useEffect, useRef, useState } from 'react';
import { Button } from '@/components/button';
import { inWords } from '@/lib/form-words';
import { type FormText, print } from '@/lib/forms';
import { words } from '@/lib/words';

const w = words.forms.clash;
type Flat = Map<string, { name: string; print: string }>;

/** Every question by its short name, a repeat group without what is inside it. */
function flat({ definition, serves }: FormText): Flat {
  const language = definition.languages[0] ?? 'en';
  const all = definition.sections.flatMap((one) =>
    one.questions.flatMap((q) => [{ ...q, questions: undefined }, ...(q.questions ?? [])]),
  );
  return new Map(
    all.map((one) => [
      one.key,
      {
        name: inWords(one.label, language) || one.key,
        print: print([one, [...(serves[one.key] ?? [])].sort()]),
      },
    ]),
  );
}
/** Everything but the questions themselves: the name, the texts, the sections and the order. */
const frame = ({ title, definition: { sections, ...head } }: FormText) =>
  print([
    title.trim(),
    head,
    sections.map(({ questions, ...one }) => [
      one,
      questions.map((q) => [q.key, (q.questions ?? []).map((child) => child.key)]),
    ]),
  ]);

/** Two texts for one form. Nothing is replaced until the person has seen both and chosen. */
export function Clash({
  mine,
  theirs,
  keep,
  take,
}: {
  mine: FormText;
  theirs: FormText;
  keep: () => Promise<void>;
  take: () => void;
}) {
  const [busy, setBusy] = useState(false);
  const title = useRef<HTMLHeadingElement>(null);
  useEffect(() => title.current?.focus(), []);
  const [ours, other] = [flat(mine), flat(theirs)];
  const whole = frame(mine) !== frame(theirs);
  const list = (from: Flat, to: Flat, only: string) => (
    <ul className="mt-3">
      {whole && <Row tag={w.different}>{w.whole}</Row>}
      {[...from].map(([key, one]) => {
        const same = to.get(key);
        return (
          one.print !== same?.print && (
            <Row key={key} tag={same ? w.different : only}>
              {one.name}
            </Row>
          )
        );
      })}
    </ul>
  );
  return (
    <section aria-labelledby="clash" className="mt-4">
      <div role="alert" className="border-l-[3px] border-brass bg-panel p-4">
        <h2 id="clash" ref={title} tabIndex={-1} className="outline-none">
          {w.title}
        </h2>
        <p>{w.body}</p>
        <p>{w.warn}</p>
      </div>
      <div className="mt-4 grid gap-6 md:grid-cols-2">
        <Side title={w.mine} count={ours.size}>
          <Button
            kind="quiet"
            label={w.keep}
            busy={busy}
            onClick={async () => {
              setBusy(true);
              await keep();
              setBusy(false);
            }}
          />
          {list(ours, other, w.only.mine)}
        </Side>
        <Side title={w.theirs} count={other.size}>
          <Button kind="quiet" label={w.take} busy={busy} onClick={take} />
          {list(other, ours, w.only.theirs)}
        </Side>
      </div>
    </section>
  );
}

const Side = ({
  title,
  count,
  children,
}: {
  title: string;
  count: number;
  children: ReactNode;
}) => (
  <section aria-label={title} className="min-w-0 bg-panel p-4">
    <h3 className="font-label text-label font-semibold">{title}</h3>
    <p className="mb-3 text-small text-dust">{w.questions(count)}</p>
    {children}
  </section>
);

const Row = ({ tag, children }: { tag: string; children: ReactNode }) => (
  <li className="border-b border-raised py-2">
    <span className="block text-small text-brass">
      <span aria-hidden="true">▲ </span>
      {tag}
    </span>
    {children}
  </li>
);
