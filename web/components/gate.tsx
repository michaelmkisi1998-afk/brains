'use client';

import type { ReactNode, Ref } from 'react';
import { useNotices } from '@/lib/notices';
import { words } from '@/lib/words';
import { Footer } from './footer';
import { Speaker } from './sounds';
import { Tips } from './tips';
import { World } from './world';

/** The page before the base: sign in, enlist and reset. */
export function Gate({
  title,
  line,
  children,
  below,
  heading,
  tips = true,
}: {
  title: string;
  line: string;
  children: ReactNode;
  below?: ReactNode;
  /** To move the focus here when one step follows another on the same page. */
  heading?: Ref<HTMLHeadingElement>;
  tips?: boolean;
}) {
  const { data } = useNotices();
  return (
    <div className="mx-auto flex min-h-dvh w-full max-w-[30rem] flex-col px-4 pt-[22dvh] pb-2 sm:pt-[12dvh]">
      <World place="gate" />
      <header className="mb-3 flex flex-wrap items-start justify-between gap-x-4 bg-panel px-6 py-3">
        <div>
          <p className="font-stencil text-heading">{words.brand.name}</p>
          <p className="text-small text-dust">{words.brand.line}</p>
        </div>
        <Speaker className="-mr-3" />
      </header>
      <main id="content" className="cut border-t-[3px] border-brass bg-panel p-6">
        <h1 ref={heading} tabIndex={-1} className="outline-none">
          {title}
        </h1>
        <p className="mb-6 text-dust">{line}</p>
        {data?.maintenance && (
          <p role="status" className="mb-6 border-l-[3px] border-brass bg-raised p-4">
            <span className="font-semibold">{words.notices.closed}. </span>
            {data.maintenance}
          </p>
        )}
        {children}
      </main>
      {below && <div className="mt-3 bg-panel px-6 py-3">{below}</div>}
      {/* Under everything else, so that a tip that arrives late never moves the form. */}
      <div className="mt-auto pt-8">
        {tips && <Tips />}
        <Footer />
      </div>
    </div>
  );
}
