import Link from 'next/link';
import { isLook } from '@/lib/look';
import { type Says, type Source, sourcePath, warningsOf } from '@/lib/sources';
import { words } from '@/lib/words';

const w = words.claims;
const SHAPE = {
  supported: ['✓', 'text-clear'],
  partly_supported: ['▲', 'text-brass'],
  not_supported: ['◆', 'text-alert'],
  no_full_text: ['■', 'text-brass'],
} as const;

/** What one source says about one sentence: the exact words, or a warning that stays. */
export function SourceSays({
  project,
  says,
  source,
}: {
  project: string;
  says: Says;
  /** Nothing if it is not in the library any more. */
  source?: Source;
}) {
  const { verdict, explanation, passage, page, read_from } = says;
  const [shape, colour] = verdict ? SHAPE[verdict] : ['○', 'text-dust'];
  const warnings = warningsOf(says, source);
  const more = [page && w.page(page), read_from && w.from[read_from]].filter(Boolean).join(', ');
  return (
    <div>
      <p>
        {source ? (
          <Link href={sourcePath(project, source.id)} className="inline-flex min-h-6 items-center">
            {says.title}
          </Link>
        ) : (
          says.title
        )}
      </p>
      <p className="font-semibold">
        <span aria-hidden="true" className={colour}>
          {shape}{' '}
        </span>
        {verdict ? w.verdicts[verdict] : w.unseen}
      </p>
      {warnings.map((text) => (
        <p key={text} className="my-2 border-l-[3px] border-alert bg-raised p-3">
          <span aria-hidden="true" className="text-alert">
            ▲{' '}
          </span>
          {text}
        </p>
      ))}
      {passage && (
        <figure className="my-2">
          <figcaption className="text-small text-dust">
            {w.passage}
            {more && ` (${more})`}
          </figcaption>
          <blockquote className="border-l-[3px] border-clear pl-3">{passage}</blockquote>
        </figure>
      )}
      {explanation && !warnings.includes(explanation) && <p>{explanation}</p>}
      {verdict === 'not_supported' && !isLook(project) && (
        <p className="mt-2">
          <span className="font-semibold">{w.wrong}</span> {w.wrongBody}
        </p>
      )}
      {verdict &&
        verdict !== 'no_full_text' &&
        source?.access_level === 'abstract' &&
        !source.file_id && (
          <p className="mt-2 text-small text-dust">
            {isLook(project) ? words.sources.one.abstractThere : w.abstractOnly}
          </p>
        )}
    </div>
  );
}
