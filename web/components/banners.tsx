'use client';

import { useQuery } from '@tanstack/react-query';
import Link from 'next/link';
import { useState } from 'react';
import { api, ask, type Me } from '@/lib/api';
import { useNotices } from '@/lib/notices';
import { words } from '@/lib/words';

const w = words.notices;
const BAR = 'border-b border-raised border-l-[3px] border-l-brass bg-panel';
const IN = 'mx-auto flex flex-wrap items-center gap-x-6 gap-y-1 px-4 py-2';

/** The strip over a project that belongs to somebody else. */
export function LookBar({ width }: { width: string }) {
  return (
    <div className={BAR}>
      <div className={`${IN} ${width}`}>
        <p className="min-w-0 flex-1 basis-60 font-semibold">
          <span aria-hidden="true" className="text-brass">
            ■{' '}
          </span>
          {words.looking.bar}
        </p>
        <Link href="/admin/people" className="inline-flex min-h-12 items-center">
          {words.looking.back}
        </Link>
      </div>
    </div>
  );
}

/** What HQ says to everyone who is signed in. */
export function Banners({ me, width }: { me: Me; width: string }) {
  const { data } = useNotices();
  return (
    <>
      {data?.maintenance && (
        <div role="status" className={BAR}>
          <div className={`${IN} ${width}`}>
            <p>
              <span className="font-semibold">{me.is_admin ? w.adminsOnly : `${w.closed}.`} </span>
              {data.maintenance}
            </p>
          </div>
        </div>
      )}
      <Announcements user={me.id} width={width} />
    </>
  );
}

function Announcements({ user, width }: { user: string; width: string }) {
  const place = `brains-read-${user}`;
  const [read, setRead] = useState(() => readFrom(place));
  const { data } = useQuery({
    queryKey: ['announcements'],
    queryFn: async () => (await ask(api.GET('/api/v1/announcements'))).items,
    staleTime: 60_000,
    refetchInterval: 5 * 60_000,
  });
  const news = data?.filter((one) => !read.includes(one.id)) ?? [];
  if (!data || !news.length) return null;
  function hide(id: string) {
    // Only those that are still shown, so that the list never grows without end.
    const next = [...read.filter((old) => data?.some((one) => one.id === old)), id];
    setRead(next);
    try {
      localStorage.setItem(place, JSON.stringify(next));
    } catch {
      // It comes back with the next page, and nothing is lost.
    }
  }
  return (
    <section aria-label={w.announcements} className={BAR}>
      {news.map((one) => (
        <div key={one.id} className={`${IN} ${width}`}>
          <p className="min-w-0 flex-1 basis-60 whitespace-pre-line">{one.text}</p>
          <button
            type="button"
            onClick={() => hide(one.id)}
            className="min-h-12 cursor-pointer text-intel underline"
          >
            {w.hideThis}
          </button>
        </div>
      ))}
    </section>
  );
}

function readFrom(place: string): string[] {
  try {
    const kept: unknown = JSON.parse(localStorage.getItem(place) ?? '[]');
    return Array.isArray(kept) ? kept : [];
  } catch {
    return [];
  }
}
