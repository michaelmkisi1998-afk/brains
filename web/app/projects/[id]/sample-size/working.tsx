import type { Calculation } from '@/lib/plans';
import { showNumber } from '@/lib/plans';
import { words } from '@/lib/words';

const w = words.size;

/** Every input and every step, so that a supervisor can follow it with a pocket calculator. */
export function Working({ made, open = false }: { made: Calculation; open?: boolean }) {
  return (
    <>
      {made.groups.length > 1 && (
        <ul>
          {made.groups.map((one) => (
            <li key={one.name}>
              {one.name}: <strong className="tabular-nums">{showNumber(one.people)}</strong>
            </li>
          ))}
        </ul>
      )}
      {!!made.events && <p>{w.events(showNumber(made.events))}</p>}
      {made.cautions.map((one) => (
        <p key={one} className="mt-2 max-w-prose border-l-[3px] border-brass pl-3">
          <span aria-hidden="true" className="text-brass">
            ▲{' '}
          </span>
          {one}
        </p>
      ))}
      <details open={open} className="mt-1">
        <summary className="flex min-h-12 w-fit cursor-pointer items-center text-intel underline">
          {w.working}
        </summary>
        <p className="max-w-prose">
          <span className="text-dust">{w.formula}: </span>
          {made.formula}
        </p>
        <h4 className="mt-3 font-semibold">{w.inputs}</h4>
        <ul className="max-w-prose">
          {made.inputs.map((one) => (
            <li key={one.name} className="border-b border-raised py-1">
              {one.name} = <strong className="tabular-nums">{showNumber(one.value)}</strong>
              <span className="block text-small text-dust">{one.meaning}</span>
              {one.reason && <span className="block text-small">{one.reason}</span>}
            </li>
          ))}
        </ul>
        <ol className="mt-3 max-w-prose list-decimal pl-6">
          {made.steps.map((one) => (
            <li key={one.what} className="py-1">
              {one.what}
              <span className="wrap-anywhere block text-small tabular-nums">
                {one.working} = <strong>{showNumber(Number(one.result.toPrecision(6)))}</strong>
              </span>
            </li>
          ))}
        </ol>
      </details>
    </>
  );
}
