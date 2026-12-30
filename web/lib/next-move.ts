import { areaPath } from './areas';
import { checkPath, type DocumentShown } from './documents';
import type { Comment } from './orders';
import { issuePath, type Recon } from './recon';
import type { Study } from './research';
import { words } from './words';

const w = words.research.next.moves;

type Facts = {
  documents: DocumentShown[];
  /** The check of the document that `subject` names, if there is one. */
  recon?: Recon;
  orders: Comment[];
  study: Study;
};
export type Move = { kind: keyof typeof w; says: string; to: string };

/** The document that the next move is about: the newest one that can be used. */
export const subject = (documents: DocumentShown[]) =>
  documents
    .filter((one) => one.parse_status !== 'queued' && one.parse_status !== 'failed')
    .sort((a, b) => b.created_at.localeCompare(a.created_at))[0];

/** One suggestion with its reason, from what is known already. Often there is none. */
export function nextMove(project: string, facts: Facts): Move | undefined {
  const { documents, recon, orders, study } = facts;
  if (!documents.length) {
    return { kind: 'bring', says: w.bring.says, to: `/projects/${project}/chapters/new` };
  }
  const document = subject(documents);
  if (document?.source_file_id && !document.confirmed_at) {
    return {
      kind: 'check',
      says: w.check.says(document.title),
      to: checkPath(project, document.id),
    };
  }
  if (document && recon && !recon.audit) {
    const to = areaPath(project, 'recon', document.id);
    return { kind: 'recon', says: w.recon.says(document.title), to };
  }
  const worst = recon?.issues.find((one) => one.status === 'open' && one.severity === 'critical');
  if (document && worst) {
    const to = issuePath(project, document.id, worst.id);
    return { kind: 'critical', says: w.critical.says(worst.title), to };
  }
  const open = orders.filter((one) => one.status === 'open').length;
  if (open) return { kind: 'orders', says: w.orders.says(open), to: areaPath(project, 'orders') };
  const [mark] = study.out_of_date;
  if (mark)
    return { kind: 'dated', says: w.dated.says(mark.name), to: areaPath(project, 'structure') };
  return undefined;
}
