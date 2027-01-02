import { Lock } from 'lucide-react';
import type { Line } from '@/lib/fieldwork';
import { words } from '@/lib/words';

const w = words.fieldwork.record;

/** One answer. It says so if there is none, or if it is locked away. */
export function Answer({ line, looking }: { line: Line; looking: boolean }) {
  if (line.rows) {
    return (
      <ol className="mt-1 border-l-2 border-line pl-4">
        {line.rows.map((row, n) => (
          // biome-ignore lint/suspicious/noArrayIndexKey: a row has no other name.
          <li key={n} className="mb-3">
            <p className="text-small text-dust">
              {line.label}: {n + 1}
            </p>
            <Answers lines={row} looking={looking} />
          </li>
        ))}
      </ol>
    );
  }
  if (line.hidden) {
    return (
      <span className="text-dust">
        <Lock aria-hidden="true" className="mr-1 inline size-4" />
        {looking ? w.hiddenThere : w.hidden}
      </span>
    );
  }
  if (!line.text) return <span className="text-dust">{w.noAnswer}</span>;
  return <span className="whitespace-pre-line">{line.text}</span>;
}

/** Questions with their answers, in the order of the form. */
export const Answers = ({ lines, looking }: { lines: Line[]; looking: boolean }) => (
  <dl>
    {lines.map((line) => (
      <div key={line.key} className="border-b border-raised py-2">
        <dt className="text-small text-dust">{line.label}</dt>
        <dd>
          <Answer line={line} looking={looking} />
        </dd>
      </div>
    ))}
  </dl>
);
