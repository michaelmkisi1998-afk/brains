'use client';

import { useQuery, useQueryClient } from '@tanstack/react-query';
import { House, LogOut, RadioTower, UserRound } from 'lucide-react';
import Link from 'next/link';
import { usePathname, useRouter } from 'next/navigation';
import { type ReactNode, useEffect, useState } from 'react';
import { api, ask, type Me, Refusal, refusals } from '@/lib/api';
import { belongsTo, onOtherPerson } from '@/lib/device-store';
import { isLook } from '@/lib/look';
import { words } from '@/lib/words';
import { placeOf } from '@/lib/world';
import { Banners, LookBar } from './banners';
import { MenuLabel } from './button';
import { Door } from './door';
import { Footer } from './footer';
import { useLeaving } from './leaving';
import { BottomBar, ProjectNav } from './project-nav';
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
    ['/home', 'home', House],
    ['/account', 'account', UserRound],
    ...(me?.is_admin ? ([['/admin', 'hq', RadioTower]] as const) : []),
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
        <div
          className={`mx-auto flex items-center gap-x-3 px-4 sm:flex-wrap sm:gap-x-6 sm:gap-y-1 sm:py-2 ${width}`}
        >
          <p className="font-stencil text-heading">
            <span aria-hidden="true" className="sm:hidden">
              {words.brand.mark}
            </span>
            <span className="max-sm:sr-only">{words.brand.name}</span>
          </p>
          {me && (
            <nav
              aria-label={words.frame.menu}
              className="-mr-2 flex flex-1 flex-wrap justify-end wrap-normal sm:-mx-3 sm:justify-start sm:gap-1"
            >
              {links.map(([to, name, icon]) => (
                <Link
                  key={to}
                  href={to}
                  aria-current={isIn(to, here, looking) ? 'page' : undefined}
                  className="flex min-h-12 min-w-11 flex-auto flex-col border-b-[3px] border-transparent px-1 py-1 text-bone sm:flex-none sm:px-3 no-underline hover:bg-raised aria-[current]:border-brass"
                >
                  <MenuLabel of={words.frame[name]} short={words.frame.short[name]} icon={icon} />
                </Link>
              ))}
              <Speaker small className="flex-auto sm:ml-auto sm:flex-none" />
              <button
                type="button"
                onClick={signOut}
                disabled={leaving}
                className="flex min-h-12 flex-auto cursor-pointer flex-col px-1 py-1 text-left hover:bg-raised sm:flex-none sm:px-3"
              >
                <MenuLabel
                  of={words.frame.signOut}
                  short={words.frame.short.signOut}
                  icon={LogOut}
                />
              </button>
            </nav>
          )}
        </div>
      </header>
      {me && <ProjectNav width={width} />}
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
      {me && <BottomBar />}
      {dialog}
    </>
  );
}

const isIn = (to: string, here: string, looking: boolean) =>
  here === to || (to === '/admin' && (looking || here.startsWith('/admin/')));
