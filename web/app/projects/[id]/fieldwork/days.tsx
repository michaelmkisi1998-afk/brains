'use client';

import { useQuery } from '@tanstack/react-query';
import { useState } from 'react';
import { Titled } from '@/components/button';
import { Choice } from '@/components/form';
import { Fault, Loading } from '@/components/states';
import { type Days, fieldApi, recordsKey, showDay, topOf } from '@/lib/fieldwork';
import { words } from '@/lib/words';

const w = words.fieldwork.days;

/** How many records arrived on each day. Never where the people are. */
export function DaysPart({ project, forms }: { project: string; forms: Record<string, string> }) {
  const [form, setForm] = useState('');
  const [range, setRange] = useState<string>('30');
  const query = { form: form || undefined, days: Number(range) };
  const { data, error, refetch, isPlaceholderData } = useQuery({
    queryKey: [...recordsKey(project), 'days', query],
    queryFn: () => fieldApi(project).days(query),
    placeholderData: (old) => old,
  });
  return (
    <section aria-labelledby="days" className="mt-10">
      <h2 id="days">
        <Titled of={w.title} />
      </h2>
      <div className="mt-3 flex flex-wrap gap-x-6">
        <div className="min-w-0 flex-1 basis-40 sm:max-w-48">
          <Choice
            id="range"
            label={<span className="font-semibold">{w.range}</span>}
            options={w.ranges}
            value={range}
            onChange={(e) => setRange(e.target.value)}
          />
        </div>
        <div className="min-w-0 flex-1 basis-60 sm:max-w-96">
          <Choice
            id="days-form"
            label={<span className="font-semibold">{w.form}</span>}
            empty={w.everyForm}
            options={forms}
            value={form}
            onChange={(e) => setForm(e.target.value)}
          />
        </div>
      </div>
      {data ? (
        <div className={isPlaceholderData ? 'opacity-60' : ''}>
          <Chart key={`${form} ${data.items.length}`} of={data} />
        </div>
      ) : (
        !error && <Loading />
      )}
      {error && <Fault error={error} again={refetch} />}
    </section>
  );
}

function Chart({ of: { items, time_zone } }: { of: Days }) {
  const [chosen, setChosen] = useState<number>();
  const all = items.reduce((sum, one) => sum + one.received, 0);
  const best = items.reduce(
    (most, one, n) => (one.received > (items[most]?.received ?? 0) ? n : most),
    0,
  );
  const top = topOf(items[best]?.received ?? 0);
  const at = Math.min(chosen ?? items.length - 1, items.length - 1);
  const [now, most] = [items[at], items[best]];
  const [first, last] = [items[0], items.at(-1)];
  if (!now || !most || !first || !last) return null;
  const says = w.one(showDay(now.day), now.received);
  const move = (by: number) => setChosen(Math.max(0, Math.min(items.length - 1, at + by)));
  const keys: Record<string, () => void> = {
    ArrowLeft: () => move(-1),
    ArrowDown: () => move(-1),
    ArrowRight: () => move(1),
    ArrowUp: () => move(1),
    Home: () => setChosen(0),
    End: () => setChosen(items.length - 1),
  };
  // The space between two bars. Ninety of them on a phone leave no room for more.
  const gap = items.length > 60 ? 1 : 2;
  return (
    <>
      <p className="max-w-prose">
        {w.summary(all, items.length)} {all > 0 && w.most(most.received, showDay(most.day))}
      </p>
      <p aria-hidden="true" className="mt-3 font-semibold tabular-nums">
        {says}
      </p>
      <div className="mt-2 grid max-w-3xl grid-cols-[auto_minmax(0,1fr)] gap-x-2 text-small text-dust">
        <div
          aria-hidden="true"
          className="-my-2.5 flex flex-col justify-between text-right tabular-nums"
        >
          <span>{top.toLocaleString('en-GB')}</span>
          <span>{(top / 2).toLocaleString('en-GB')}</span>
          <span>0</span>
        </div>
        <div
          role="slider"
          tabIndex={0}
          aria-label={w.title[1]}
          aria-valuemin={1}
          aria-valuemax={items.length}
          aria-valuenow={at + 1}
          aria-valuetext={says}
          onKeyDown={(e) => {
            const go = keys[e.key];
            if (!go) return;
            e.preventDefault();
            go();
          }}
          className="relative flex h-44 border-b border-line"
        >
          <span aria-hidden="true" className="absolute inset-x-0 top-0 border-t border-raised" />
          <span aria-hidden="true" className="absolute inset-x-0 top-1/2 border-t border-raised" />
          {items.map((one, n) => (
            <span
              key={one.day}
              onPointerMove={() => setChosen(n)}
              onPointerDown={() => setChosen(n)}
              className={`relative flex min-w-0 flex-1 items-end justify-center ${n === at ? 'bg-raised' : ''}`}
            >
              {one.received > 0 && (
                <span
                  className={`rounded-t bg-intel ${n === at ? 'brightness-125' : ''}`}
                  style={{
                    width: `min(24px, 100% - ${gap}px)`,
                    height: `max(2px, ${(one.received / top) * 100}%)`,
                  }}
                />
              )}
            </span>
          ))}
        </div>
        <span />
        <p aria-hidden="true" className="mt-1 flex justify-between gap-4">
          <span>{showDay(first.day)}</span>
          <span>{showDay(last.day)}</span>
        </p>
      </div>
      <p className="mt-2 max-w-prose text-small text-dust">
        {w.hint} {w.zone(time_zone)}
      </p>
      <details className="mt-2">
        <summary className="flex min-h-12 w-fit cursor-pointer items-center text-intel underline">
          {w.table}
        </summary>
        <table className="w-full max-w-md text-left">
          <thead>
            <tr className="border-b border-line text-small text-dust">
              <th scope="col" className="py-1 font-normal">
                {w.day}
              </th>
              <th scope="col" className="py-1 text-right font-normal">
                {w.received}
              </th>
            </tr>
          </thead>
          <tbody>
            {items.toReversed().map((one) => (
              <tr key={one.day} className="border-b border-raised">
                <td className="py-1">{showDay(one.day)}</td>
                <td className="py-1 text-right tabular-nums">{one.received}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </details>
    </>
  );
}
