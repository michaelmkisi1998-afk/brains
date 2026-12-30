import { isLook } from '@/lib/look';
import { type Source, standingOf } from '@/lib/sources';
import { words } from '@/lib/words';

const w = words.sources;
const SHAPE = {
  verified: ['✓', 'text-clear'],
  yours: ['●', 'text-intel'],
  not: ['▲', 'text-brass'],
} as const;

/** Whether a source is real, in words, with the reason if nobody can say so. */
export function Standing({ of: source, project }: { of: Source; project: string }) {
  const { verification, checking, retracted } = source;
  const standing = standingOf(source);
  const [shape, colour] = SHAPE[standing];
  const says = standing === 'yours' && isLook(project) ? w.yoursThere : w.standing[standing];
  const why = w.why[verification as keyof typeof w.why];
  return (
    <span className="flex flex-wrap gap-x-4 text-small">
      {retracted && (
        <span className="font-semibold text-alert">
          <span aria-hidden="true">◆ </span>
          {w.retracted}
        </span>
      )}
      {checking === 'checking' ? (
        <span>
          <span aria-hidden="true" className="text-dust">
            ▸{' '}
          </span>
          {w.standing.checking}
        </span>
      ) : (
        <span>
          <span aria-hidden="true" className={colour}>
            {shape}{' '}
          </span>
          {says}
          {why && `: ${why}`}
        </span>
      )}
    </span>
  );
}
