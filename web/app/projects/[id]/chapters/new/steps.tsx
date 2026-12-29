import { Tips } from '@/components/tips';
import type { Progress } from '@/lib/upload';
import { words } from '@/lib/words';

const w = words.upload;
const STEPS = ['sending', 'checking', 'reading'] as const;
const mb = (bytes: number) => (bytes / 1024 / 1024).toFixed(1);

/** The real steps. A percentage is shown only for sending, where it is known. */
export function Steps({
  name,
  progress,
}: {
  name: string;
  progress: Pick<Progress, 'step'> & Partial<Progress>;
}) {
  const { step, sent = 0, all = 0, waiting, twice } = progress;
  const at = STEPS.indexOf(step);
  return (
    <section aria-label={name} className="max-w-2xl bg-panel p-6">
      <p className="mb-4 font-semibold">{name}</p>
      <ol>
        {STEPS.map((each, n) => (
          <li
            key={each}
            aria-current={n === at ? 'step' : undefined}
            className={`flex min-h-12 flex-wrap items-center gap-x-3 border-l-[3px] px-3 py-2 ${n === at ? 'border-brass bg-raised' : 'border-transparent'}`}
          >
            <span aria-hidden="true" className={n < at ? 'text-clear' : 'text-dust'}>
              {n < at ? '✓' : n === at ? '▸' : '○'}
            </span>
            <span className={n === at ? 'font-semibold' : ''}>{w.steps[each]}</span>
            <span className="text-small text-dust">
              {n < at ? w.done : n === at ? w.now : w.later}
            </span>
            {each === 'sending' && n === at && all > 0 && (
              <span className="basis-full">
                <progress
                  value={sent}
                  max={all}
                  aria-label={w.steps.sending}
                  className="h-2 w-full accent-brass"
                />
                <span className="text-small text-dust">{w.sent(mb(sent), mb(all))}</span>
              </span>
            )}
          </li>
        ))}
      </ol>
      <p role="status" className="mt-4">
        <span className="sr-only">{w.steps[step]}. </span>
        {waiting ? w.lost : step === 'sending' ? w.stay : w.leave}
      </p>
      {twice && <p className="mt-2 text-dust">{w.twice}</p>}
      {step !== 'sending' && !waiting && <p className="mt-2 text-small text-dust">{w.slow}</p>}
      <div className="mt-6 border-t border-raised pt-2">
        <Tips ask={false} />
      </div>
    </section>
  );
}
