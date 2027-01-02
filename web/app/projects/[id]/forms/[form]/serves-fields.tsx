'use client';

import Link from 'next/link';
import { areaPath } from '@/lib/areas';
import type { Item } from '@/lib/form-model';
import { inOrder, namesOf, short } from '@/lib/research';
import { words } from '@/lib/words';
import type { Bench } from './bench';
import { Piece } from './words-fields';

const w = words.forms;
const KINDS = ['objective', 'question', 'hypothesis', 'variable'];
const MOST = 20;

/** Which objectives, questions, hypotheses and variables of the study this question is for. */
export function ServesFields({
  project,
  parts,
  item: { serves },
  edit,
}: Bench & { item: Item; edit: (next: Partial<Item>) => void }) {
  const ordered = inOrder(parts);
  const names = namesOf(ordered);
  const wanted = ordered.filter((one) => KINDS.includes(one.kind));
  const chosen = wanted.filter((one) => serves.includes(one.id));
  return (
    <Piece of={w.serves} id="serves">
      {wanted.length ? (
        <>
          <p className="mb-2">
            {chosen.map((one) => names.get(one.id)).join(', ') || w.servesNone}
          </p>
          <details>
            <summary className="flex min-h-12 w-fit cursor-pointer items-center text-intel underline">
              {w.servesChoose}
            </summary>
            <p className="mb-2 text-small text-dust">{w.servesHint}</p>
            {wanted.map((one) => {
              const on = serves.includes(one.id);
              const full = !on && serves.length >= MOST;
              return (
                <label key={one.id} className="flex min-h-12 cursor-pointer items-start gap-3 py-2">
                  <input
                    type="checkbox"
                    checked={on}
                    disabled={full}
                    onChange={() =>
                      edit({
                        serves: on ? serves.filter((id) => id !== one.id) : [...serves, one.id],
                      })
                    }
                    className="mt-0.5 size-5 shrink-0 accent-brass"
                  />
                  <span>
                    {names.get(one.id)}
                    <span className="block text-small text-dust">{short(one.content)}</span>
                  </span>
                </label>
              );
            })}
            {serves.length >= MOST && <p className="text-small text-dust">{w.servesMore}</p>}
          </details>
        </>
      ) : (
        <p>
          {w.servesEmpty} <Link href={areaPath(project, 'structure')}>{w.toStudy.join(', ')}</Link>
        </p>
      )}
    </Piece>
  );
}
