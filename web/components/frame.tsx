'use client';

import { useQuery, useQueryClient } from '@tanstack/react-query';
import Link from 'next/link';
import { usePathname, useRouter } from 'next/navigation';
import { type ReactNode, useEffect, useState } from 'react';
import { api, ask, type Me, Refusal } from '@/lib/api';
import { words } from '@/lib/words';
import { TwoLines } from './button';
import { Fault, Loading } from './states';

export function useMe() {
  return useQuery({ queryKey: ['me'], queryFn: () => ask(api.GET('/api/v1/me')) });
}

/** The page around everything a signed-in person sees. */
export function Frame({ children }: { children: (me: Me) => ReactNode }) {
  const { data: me, error, refetch } = useMe();
  const router = useRouter();
  const store = useQueryClient();
  const here = usePathname();
  const [leaving, setLeaving] = useState(false);
  const signedOut = error instanceof Refusal && error.status === 401;

  useEffect(() => {
    if (signedOut) router.replace('/sign-in');
  }, [signedOut, router]);

  async function signOut() {
    setLeaving(true);
    try {
      await ask(api.POST('/api/v1/auth/sign-out'));
    } catch (problem) {
      if (!(problem instanceof Refusal) || problem.status !== 401) return setLeaving(false);
    }
    store.clear(); // The next person on this computer must not see this one's work.
    router.replace('/sign-in');
  }

  const links = [
    ['/home', words.frame.home],
    ['/account', words.frame.account],
    ...(me?.is_admin ? ([['/admin', words.frame.hq]] as const) : []),
  ] as const;

  return (
    <>
      <a
        href="#content"
        className="sr-only focus:not-sr-only focus:absolute focus:bg-night focus:p-3"
      >
        {words.skip}
      </a>
      <header className="border-b border-raised bg-panel">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center gap-x-6 gap-y-1 px-4 py-2">
          <p className="font-stencil text-heading max-sm:basis-full">{words.brand.name}</p>
          {me && (
            <nav aria-label={words.frame.menu} className="-mx-3 flex flex-1 flex-wrap sm:gap-1">
              {links.map(([to, label]) => (
                <Link
                  key={to}
                  href={to}
                  aria-current={here === to ? 'page' : undefined}
                  className="flex min-h-12 flex-col border-b-[3px] border-transparent px-3 py-1 text-bone no-underline hover:bg-raised aria-[current]:border-brass"
                >
                  <TwoLines of={label} />
                </Link>
              ))}
              <button
                type="button"
                onClick={signOut}
                disabled={leaving}
                className="flex min-h-12 cursor-pointer flex-col px-3 py-1 text-left hover:bg-raised sm:ml-auto"
              >
                <TwoLines of={words.frame.signOut} />
              </button>
            </nav>
          )}
        </div>
      </header>
      <main id="content" tabIndex={-1} className="mx-auto max-w-6xl px-4 py-8 outline-none">
        {me ? (
          children(me)
        ) : error && !signedOut ? (
          <Fault error={error} again={refetch} />
        ) : (
          <Loading />
        )}
      </main>
    </>
  );
}
