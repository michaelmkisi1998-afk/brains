import type { Say } from '@/components/said';
import type { Desk } from '@/lib/form-desk';
import type { Model } from '@/lib/form-model';
import type { Finding } from '@/lib/forms';
import type { Part } from '@/lib/research';

/** The settings of the whole form stand first in the list, as if they were a part of it. */
export const WHOLE = 'form';

export type Bench = {
  project: string;
  model: Model;
  change: Desk['change'];
  /** False on a phone, where only words can be corrected. */
  tools: boolean;
  chosen: string;
  choose: (id: string) => void;
  say: Say;
  findings: Finding[];
  parts: Part[];
  /** A version was published before, so there may be answers under the old short names. */
  published: boolean;
  /** Says what the last change took away, with the way back. It goes at the next change. */
  offerUndo: (text: string) => void;
};
