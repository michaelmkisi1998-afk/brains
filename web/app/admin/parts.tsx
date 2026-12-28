'use client';

import { type InfiniteData, useInfiniteQuery } from '@tanstack/react-query';
import { type ReactNode, useCallback, useEffect, useRef, useState } from 'react';
import { Button } from '@/components/button';
import { Fault, Loading } from '@/components/states';
import { HQ } from '@/lib/hq';
import { words } from '@/lib/words';

const w = words.hq;

/** The name of a part of HQ. The tab of the browser says it only here, after the door. */
export function Head({ of, children }: { of: keyof typeof w.parts; children?: ReactNode }) {
  const [title, plain] = w.parts[of];
  useTitle(plain);
  return (
    <header className="mb-6">
      <h1>{title}</h1>
      <p className="text-dust">{plain}</p>
      {children && <p className="mt-3 max-w-prose">{children}</p>}
    </header>
  );
}

export function useTitle(title: string) {
  useEffect(() => {
    document.title = `${title} · ${words.brand.name}`;
  }, [title]);
}

/** What was just done. It takes the focus, because the button that did it may be gone. */
export function useSaid() {
  const [said, setSaid] = useState<{ text: string; more?: ReactNode; bad?: boolean }>();
  const box = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (said?.text) box.current?.focus();
  }, [said]);
  const say = useCallback(
    (text: string, how: { more?: ReactNode; bad?: boolean } = {}) => setSaid({ text, ...how }),
    [],
  );
  const shown = (
    <div
      ref={box}
      tabIndex={-1}
      role={said?.bad ? 'alert' : 'status'}
      className={
        said?.text
          ? `mb-4 flex flex-wrap items-center gap-4 border-l-[3px] bg-panel p-3 outline-none ${said.bad ? 'border-alert' : 'border-clear'}`
          : 'sr-only'
      }
    >
      {said?.text}
      {said?.more}
    </div>
  );
  return { say, shown };
}

type Page<T> = { items: T[]; next: string | null };

/** A long list that is asked for piece by piece. */
export function useList<T>(
  name: readonly unknown[],
  get: (cursor?: string) => Promise<Page<T>>,
  every?: number,
) {
  const list = useInfiniteQuery<
    Page<T>,
    Error,
    InfiniteData<Page<T>>,
    readonly unknown[],
    string | undefined
  >({
    queryKey: [...HQ, ...name],
    queryFn: ({ pageParam }) => get(pageParam),
    initialPageParam: undefined,
    getNextPageParam: (last) => last.next ?? undefined,
    refetchInterval: every,
    // The old answer stays while a search is typed, so that the page does not jump.
    placeholderData: (old) => old,
  });
  return {
    rows: list.data?.pages.flatMap((page) => page.items),
    more: list.hasNextPage && (
      <Button
        label={w.more}
        kind="quiet"
        busy={list.isFetchingNextPage}
        onClick={() => list.fetchNextPage()}
        className="mt-4"
      />
    ),
    /** Instead of the list, while there is none. */
    instead: list.data ? null : list.error ? (
      <Fault error={list.error} again={list.refetch} />
    ) : (
      <Loading />
    ),
  };
}

export const CELL = 'px-3 py-2 align-top max-md:block max-md:py-0.5';
export const ROW = 'border-b border-raised max-md:block max-md:py-2';

/** A table that becomes a list of cards on a phone. */
export function Table({
  name,
  columns,
  children,
}: {
  name: string;
  columns: string[];
  children: ReactNode;
}) {
  return (
    // biome-ignore lint/a11y/noNoninteractiveTabindex: it scrolls, so the keyboard must reach it.
    <section aria-label={name} tabIndex={0} className="overflow-x-auto">
      <table className="wrap-break-word w-full border-collapse text-left max-md:block">
        <thead className="max-md:sr-only">
          <tr className="border-b border-line text-small text-dust">
            {columns.map((title) => (
              <th key={title} scope="col" className="px-3 py-2 font-normal">
                {title}
              </th>
            ))}
          </tr>
        </thead>
        <tbody className="max-md:block">{children}</tbody>
      </table>
    </section>
  );
}

/** One of a few, chosen at once. */
export function Filter<K extends string>({
  label,
  options,
  value,
  change,
}: {
  label: string;
  options: Record<K, string>;
  value: K;
  change: (value: K) => void;
}) {
  return (
    <fieldset className="min-w-0">
      <legend className="font-semibold">{label}</legend>
      <div className="mt-1 flex flex-wrap gap-2">
        {(Object.entries(options) as [K, string][]).map(([key, text]) => (
          <label
            key={key}
            className="flex min-h-12 cursor-pointer items-center gap-2 border border-line px-3 hover:bg-raised has-checked:border-brass has-checked:bg-raised has-focus-visible:outline-3 has-focus-visible:outline-offset-2 has-focus-visible:outline-brass"
          >
            <input
              type="radio"
              name={label}
              className="size-4 shrink-0 accent-brass"
              checked={value === key}
              onChange={() => change(key)}
            />
            {text}
          </label>
        ))}
      </div>
    </fieldset>
  );
}

/** What is typed, a moment later, so that each letter does not ask the server. */
export function useSettled(typed: string): string {
  const [settled, setSettled] = useState(typed);
  useEffect(() => {
    const later = setTimeout(() => setSettled(typed), 300);
    return () => clearTimeout(later);
  }, [typed]);
  return settled;
}

/** A choice that stays in the address, so that going back finds the same list. */
export function useKept<T extends string>(name: string, first: T): [T, (value: T) => void] {
  const [value, setValue] = useState(
    () => (new URLSearchParams(window.location.search).get(name) as T | null) ?? first,
  );
  return [
    value,
    (next) => {
      setValue(next);
      const query = new URLSearchParams(window.location.search);
      if (next === first) query.delete(name);
      else query.set(name, next);
      window.history.replaceState(null, '', `${window.location.pathname}?${query}`);
    },
  ];
}
