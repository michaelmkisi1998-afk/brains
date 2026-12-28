import { type Change, nameOf, showValue } from '@/lib/rules';
import { words } from '@/lib/words';

const w = words.rules;

/** From what to what. A row becomes a short sentence on a phone. */
export function Changes({ title, changes }: { title: string; changes: Change[] }) {
  return (
    <table className="mt-2 w-full max-w-2xl border-collapse text-left">
      <caption className="mb-2 text-left">{title}</caption>
      <thead>
        <tr className="border-b border-line text-small text-dust">
          <th className="py-1 pr-3 font-normal">{w.rule}</th>
          <th className="py-1 pr-3 font-normal">{w.from}</th>
          <th className="py-1 font-normal">{w.to}</th>
        </tr>
      </thead>
      <tbody>
        {changes.map(({ key, from, to }) => (
          <tr key={key} className="border-b border-raised align-top">
            <th scope="row" className="py-2 pr-3 font-normal">
              {nameOf(key)}
            </th>
            <td className="py-2 pr-3 text-dust">{showValue(key, from)}</td>
            <td className="py-2 font-semibold">{showValue(key, to)}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}
