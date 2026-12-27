import type { ReactNode, Ref } from 'react';
import { words } from '@/lib/words';

/** The page before the base: sign in, enlist and reset. */
export function Gate({
  title,
  line,
  children,
  below,
  heading,
}: {
  title: string;
  line: string;
  children: ReactNode;
  below?: ReactNode;
  /** To move the focus here when one step follows another on the same page. */
  heading?: Ref<HTMLHeadingElement>;
}) {
  return (
    <div className="mx-auto flex min-h-dvh w-full max-w-[30rem] flex-col justify-center px-4 py-8">
      <header className="mb-6">
        <p className="font-stencil text-heading">{words.brand.name}</p>
        <p className="text-small text-dust">{words.brand.line}</p>
      </header>
      <main id="content" className="cut border-t-[3px] border-brass bg-panel p-6">
        <h1 ref={heading} tabIndex={-1} className="outline-none">
          {title}
        </h1>
        <p className="mb-6 text-dust">{line}</p>
        {children}
      </main>
      {below && <div className="mt-4">{below}</div>}
    </div>
  );
}
