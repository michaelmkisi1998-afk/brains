import type { Look } from '@/lib/saver';
import { showClock, words } from '@/lib/words';

const w = words.editor.states;
const SIGN = { saved: '✓', saving: '…', offline: '○', failed: '▲' };

/** Says where the text is, in words and with a sign as well as a colour. */
export function SaveState({ look: { state, savedAt } }: { look: Look }) {
  const text = state === 'saved' ? w.saved(showClock(savedAt)) : w[state];
  return (
    <p
      role="status"
      data-state={state}
      className="flex min-h-12 shrink-0 items-center gap-2 px-3 text-small"
    >
      <span
        aria-hidden="true"
        className={
          state === 'saved' ? 'text-clear' : state === 'failed' ? 'text-alert' : 'text-brass'
        }
      >
        {SIGN[state]}
      </span>
      {text}
    </p>
  );
}
