import type { ReactNode } from 'react';
import type { Area } from '@/lib/areas';
import { words } from '@/lib/words';

/** The name of an area with its plain meaning, and its main action beside them. */
export function AreaHead({ area, children }: { area: Area; children?: ReactNode }) {
  const [title, plain] = words.areas.names[area];
  return (
    <header className="mb-4 flex flex-wrap items-start justify-between gap-x-6 gap-y-3">
      <div className="min-w-0">
        <h1>{title}</h1>
        <p className="text-dust">{plain}</p>
      </div>
      {children}
    </header>
  );
}

/** What a page is for, under its title. */
export const Brief = ({ children }: { children: ReactNode }) => (
  <div className="my-4 max-w-prose border-l-2 border-line pl-4">
    <p className="text-small text-dust">
      <span className="font-label text-body font-semibold text-brass uppercase">
        {words.brief[0]}
      </span>{' '}
      · {words.brief[1]}
    </p>
    <p>{children}</p>
  </div>
);

/** Something to know that stays until it is no longer true. */
export function Notice({
  children,
  tone = 'brass',
  role,
}: {
  children: ReactNode;
  tone?: 'brass' | 'alert' | 'clear' | 'line';
  role?: 'status' | 'alert';
}) {
  const border = {
    brass: 'border-brass',
    alert: 'border-alert',
    clear: 'border-clear',
    line: 'border-line',
  }[tone];
  return (
    <div role={role} className={`mb-4 border-l-[3px] bg-panel p-4 ${border}`}>
      {children}
    </div>
  );
}
