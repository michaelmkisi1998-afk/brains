'use client';

import { useQuery, useQueryClient } from '@tanstack/react-query';
import Link from 'next/link';
import { usePathname, useRouter } from 'next/navigation';
import { type ReactNode, useEffect, useState } from 'react';
import { api, ask, type Me, Refusal, refusals } from '@/lib/api';
import { belongsTo, onOtherPerson } from '@/lib/device-store';
import { isLook } from '@/lib/look';
import { words } from '@/lib/words';
import { placeOf } from '@/lib/world';
import { Banners, LookBar } from './banners';
import { TwoLines } from './button';
import { Door } from './door';
import { Footer } from './footer';
import { useLeaving } from './leaving';
import { Speaker } from './sounds';
import { Closed, Fault, isClosed, Loading, Missing } from './states';
import { World } from './world';

export function useMe() {
  return useQuery({
    queryKey: ['me'],
    queryFn: () => ask(api.GET('/api/v1/me')),
    // A closed BRAINS opens again by itself.
    refetchInterval: ({ state }) => isClosed(state.error) && 60_000,
  });
}

/** The page around everything a signed-in person sees. */
export function Frame({
  children,
  wide = false,
}: {
  children: (me: Me) => ReactNode;
  wide?: boolean;
}) {
  const { data: me, error, refetch } = useMe();
  const router = useRouter();
  const store = useQueryClient();
  const here = usePathname();
  const [leaving, setLeaving] = useState(false);
  const { mayGo, dialog } = useLeaving();
  const [owner, setOwner] = useState('');
  const id = me?.id;
  // The owner looks at somebody's project. That is a part of HQ, whatever the address.
  const looking = isLook(here.split('/')[2]);
  const signedOut = error instanceof Refusal && error.status === 401;

  useEffect(() => {
    if (signedOut) router.replace('/sign-in');
  }, [signedOut, router]);

  useEffect(() => {
    // Another person's work leaves this browser before anything of this one is shown.
    if (id)
      belongsTo(id).then(
        () => setOwner(id),
        () => setOwner(id),
      );
  }, [id]);
  useEffect(() => {
    // HQ closes after half an hour, and BRAINS may close while somebody works.
    const again = (key: string) => () => store.invalidateQueries({ queryKey: [key] });
    const [code, closed] = [again('me'), again('notices')];
    refusals.addEventListener('code_needed', code);
    refusals.addEventListener('maintenance', closed);
    return () => {
      refusals.removeEventListener('code_needed', code);
      refusals.removeEventListener('maintenance', closed);
    };
  }, [store]);
  useEffect(() => onOtherPerson(() => window.location.replace('/home')), []);

  async function signOut() {
    setLeaving(true);
    if (!(await mayGo())) return setLeaving(false);
    try {
      await ask(api.POST('/api/v1/auth/sign-out'));
    } catch (problem) {
      if (!(problem instanceof Refusal) || problem.status !== 401) return setLeaving(false);
    }
    await belongsTo(undefined).catch(() => {});
    store.clear(); // The next person on this computer must not see this one's work.
    router.replace('/sign-in');
  }

  const width = wide ? 'max-w-[96rem]' : 'max-w-6xl';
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
      <World place={looking ? 'control' : placeOf(here)} />
      <header className="border-b border-raised bg-panel">
        <div className={`mx-auto flex flex-wrap items-center gap-x-6 gap-y-1 px-4 py-2 ${width}`}>
          <p className="font-stencil text-heading max-sm:basis-full">{words.brand.name}</p>
          {me && (
            <nav aria-label={words.frame.menu} className="-mx-3 flex flex-1 flex-wrap sm:gap-1">
              {links.map(([to, label]) => (
                <Link
                  key={to}
                  href={to}
                  aria-current={isIn(to, here, looking) ? 'page' : undefined}
                  className="flex min-h-12 flex-col border-b-[3px] border-transparent px-3 py-1 text-bone no-underline hover:bg-raised aria-[current]:border-brass"
                >
                  <TwoLines of={label} />
                </Link>
              ))}
              <Speaker className="sm:ml-auto" />
              <button
                type="button"
                onClick={signOut}
                disabled={leaving}
                className="flex min-h-12 cursor-pointer flex-col px-3 py-1 text-left hover:bg-raised"
              >
                <TwoLines of={words.frame.signOut} />
              </button>
            </nav>
          )}
        </div>
      </header>
      {me &&
        owner === id &&
        (looking ? (
          me.is_owner && me.hq_open && <LookBar width={width} />
        ) : (
          <Banners me={me} width={width} />
        ))}
      <main
        id="content"
        tabIndex={-1}
        className={`mx-auto bg-night/95 px-4 py-8 outline-none sm:px-8 ${width} ${here === '/home' ? 'mt-[34dvh]' : 'min-h-[60dvh]'}`}
      >
        {me && owner === id ? (
          looking && !me.is_owner ? (
            <Missing />
          ) : looking && !me.hq_open ? (
            <Door />
          ) : (
            children(me)
          )
        ) : isClosed(error) ? (
          <Closed error={error} again={refetch} />
        ) : error && !signedOut ? (
          <Fault error={error} again={refetch} />
        ) : (
          <Loading tips />
        )}
      </main>
      <div className={`mx-auto pb-4 ${width}`}>
        <Footer help={!!me} />
      </div>
      {dialog}
    </>
  );
}

const isIn = (to: string, here: string, looking: boolean) =>
  here === to || (to === '/admin' && (looking || here.startsWith('/admin/')));
