import { isDate } from './form-rules';
import type { Definition, Leaf, Limits, QuestionType, Rule, Sum, Titles } from './forms';
import { showDate, words } from './words';

const w = words.forms;

/** What the words about a rule need to know of a question. */
type Known = { type: QuestionType; label: Titles; options?: { value: string; label: Titles }[] };
export type Find = (key: string) => Known | undefined;

export const inWords = (titles: Titles | undefined, language: string) => titles?.[language]?.trim();

/** Finds a question by its short name in a form that is only read. */
export function finder({ sections }: Definition): Find {
  const all = sections.flatMap((one) => one.questions.flatMap((q) => [q, ...(q.questions ?? [])]));
  const known = new Map(all.map((one) => [one.key, one]));
  return (key) => known.get(key);
}

const nameOf = (key: string, find: Find, language: string) =>
  key ? `“${inWords(find(key)?.label, language) || key}”` : w.rule.unset;

export const howWords = (how: Leaf['is'], type?: QuestionType): string =>
  ((type === 'date' || type === 'time') && w.rule.dated[how]) || w.rule.hows[how];

export function valueWords(value: Leaf['value'], known: Known | undefined, language: string) {
  if (value === undefined || value === null || value === '') return w.rule.unset;
  if (typeof value === 'boolean') return value ? 'yes' : 'no';
  if (typeof value === 'string' && known?.type === 'date' && isDate(value)) return showDate(value);
  const option = known?.options?.find((one) => one.value === value);
  return option ? `“${inWords(option.label, language) || value}”` : String(value);
}

/** A rule of any depth, as a sentence. */
export function ruleInWords(rule: Rule, find: Find, language: string): string {
  if ('not' in rule) return w.rule.not(ruleInWords(rule.not, find, language));
  if ('question' in rule) {
    const known = find(rule.question);
    const says = `${nameOf(rule.question, find, language)} ${howWords(rule.is, known?.type)}`;
    if (rule.is === 'answered' || rule.is === 'not_answered') return says;
    return `${says} ${valueWords(rule.value, known, language)}`;
  }
  const [list, join] = 'all' in rule ? [rule.all, w.rule.and] : [rule.any, w.rule.or];
  return list
    .map((one) => {
      const says = ruleInWords(one, find, language);
      return list.length > 1 && ('all' in one || 'any' in one) ? `(${says})` : says;
    })
    .join(join);
}

const SIGN = { add: ' + ', subtract: ' − ', multiply: ' × ', divide: ' ÷ ' };

/** A calculation of any depth, in words and signs. */
export function sumInWords(sum: Sum, find: Find, language: string): string {
  const name = (key: string) => nameOf(key, find, language);
  if ('number' in sum) return String(sum.number);
  if ('today' in sum) return w.sum.says.today;
  if ('answer' in sum) return name(sum.answer);
  if ('count_of' in sum) return w.sum.says.count(name(sum.count_of));
  if ('sum_of' in sum) return w.sum.says.over(name(sum.sum_of[1]), name(sum.sum_of[0]));
  if ('round' in sum)
    return w.sum.says.round(sumInWords(sum.round[0], find, language), sum.round[1]);
  if ('years_between' in sum) {
    const [from, to] = sum.years_between;
    return w.sum.says.years(sumInWords(from, find, language), sumInWords(to, find, language));
  }
  const [how, list] = Object.entries(sum)[0] as [keyof typeof SIGN, Sum[]];
  return list
    .map((one) => {
      const says = sumInWords(one, find, language);
      return 'answer' in one || 'number' in one ? says : `(${says})`;
    })
    .join(SIGN[how]);
}

/** The limits in words, or nothing if there are none. */
export function limitsInWords(type: QuestionType, limits: Limits | null | undefined): string {
  if (!limits) return '';
  const { min, max, min_length, max_length, not_future, format } = limits;
  const show = (one: string | number) =>
    type === 'date' && typeof one === 'string' && isDate(one) ? showDate(one) : String(one);
  const range = (low?: string | number | null, high?: string | number | null) => {
    const [least, most] = [low ?? undefined, high ?? undefined];
    if (least !== undefined && most !== undefined)
      return w.reading.between(show(least), show(most));
    if (least !== undefined) return w.reading.least(show(least));
    return most === undefined ? '' : w.reading.most(show(most));
  };
  const letters = range(min_length, max_length);
  return [
    range(min, max),
    letters && `${letters} ${w.reading.letters}`,
    not_future && w.notFuture,
    format && w.formats[format],
  ]
    .filter(Boolean)
    .join('. ');
}
