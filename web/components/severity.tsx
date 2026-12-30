import type { Severity } from '@/lib/recon';
import { words } from '@/lib/words';

const SHAPE: Record<Severity, [shape: string, colour: string]> = {
  critical: ['◆', 'text-alert'],
  major: ['▲', 'text-brass'],
  moderate: ['■', 'text-intel'],
  minor: ['●', 'text-dust'],
};

export const Shape = ({ of }: { of: Severity }) => (
  <span aria-hidden="true" className={SHAPE[of][1]}>
    {SHAPE[of][0]}
  </span>
);

/** A shape, a colour and a word, so that none of them is needed alone. */
export const SeverityMark = ({ of }: { of: Severity }) => (
  <span className="whitespace-nowrap">
    <Shape of={of} /> {words.recon.severity[of]}
  </span>
);
