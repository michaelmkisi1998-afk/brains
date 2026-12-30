import type { LucideIcon } from 'lucide-react';
import type { ComponentProps } from 'react';
import { words } from '@/lib/words';

type Pair = readonly [title: string, plain: string];

const LOOK = 'inline-flex min-h-12 flex-col justify-center px-4 py-1.5 text-left cursor-pointer';
const KIND = {
  main: 'cut bg-brass text-night hover:brightness-110',
  quiet: 'border border-line text-bone hover:bg-raised',
  /** Only for what takes something away, and only in the box that asks first. */
  danger: 'cut bg-alert text-night hover:brightness-110',
};
type Kind = keyof typeof KIND;

/** A military label always carries its plain meaning. */
export function TwoLines({ of: [title, plain] }: { of: Pair }) {
  return (
    <>
      <span className="font-label text-label font-semibold uppercase">
        {title}
        <span className="sr-only">,</span>{' '}
      </span>
      <span className="text-small">{plain}</span>
    </>
  );
}

/** Two lines, or on a phone an icon with the plain word. Screen readers hear both words there too. */
export function MenuLabel({
  of,
  short,
  icon: Icon,
}: {
  of: Pair;
  short: string;
  icon?: LucideIcon;
}) {
  return (
    <>
      <span className="hidden sm:contents">
        <TwoLines of={of} />
      </span>
      <span className="flex flex-col items-center sm:hidden">
        {Icon && <Icon aria-hidden="true" className="size-5" />}
        <span className="text-small">
          {of[0] !== short && <span className="sr-only">{of[0]}, </span>}
          {short}
        </span>
      </span>
    </>
  );
}

/** The same for a heading: the plain line stands under it. */
export function Titled({ of: [title, plain] }: { of: Pair }) {
  return (
    <>
      {title}
      <span className="sr-only">,</span>{' '}
      <span className="block font-sans text-small font-normal text-dust normal-case">{plain}</span>
    </>
  );
}

export function Button({
  label,
  busy,
  kind = 'main',
  className = '',
  ...rest
}: { label: Pair | string; busy?: boolean; kind?: Kind } & ComponentProps<'button'>) {
  return (
    <button
      type="button"
      aria-disabled={busy}
      data-sound={kind === 'quiet' ? 'click' : 'heavy'}
      {...rest}
      className={`${LOOK} ${KIND[kind]} ${busy ? 'cursor-progress opacity-70' : ''} ${className}`}
      onClick={busy ? (e) => e.preventDefault() : rest.onClick}
    >
      {busy ? (
        <span className="font-label text-label font-semibold">{words.working}</span>
      ) : typeof label === 'string' ? (
        <span className="font-label text-label font-semibold">{label}</span>
      ) : (
        <TwoLines of={label} />
      )}
    </button>
  );
}

export const linkLook = (kind: Kind = 'main') => `${LOOK} ${KIND[kind]} no-underline`;
