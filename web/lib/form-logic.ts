import type { How, Leaf, QuestionType, Rule, Sum } from './forms';

/**
 * Rules and calculations as a person can edit them. Anything deeper than that is `undefined` here.
 * It is then shown in words and stays exactly as it is.
 */

// Rules

export type SimpleRule = {
  /** "Do not ask this if", in place of "Ask this only if". */
  not: boolean;
  join: 'all' | 'any';
  lines: Leaf[];
};

export function toSimple(rule: Rule): SimpleRule | undefined {
  if ('not' in rule) {
    const inner = toSimple(rule.not);
    return inner && !inner.not ? { ...inner, not: true } : undefined;
  }
  if ('question' in rule) return { not: false, join: 'all', lines: [rule] };
  const [join, lines] = 'all' in rule ? (['all', rule.all] as const) : (['any', rule.any] as const);
  const leaves = lines.filter((one): one is Leaf => 'question' in one);
  return leaves.length === lines.length ? { not: false, join, lines: leaves } : undefined;
}

export function fromSimple({ not, join, lines }: SimpleRule): Rule | undefined {
  const [first] = lines;
  if (!first) return undefined;
  const rule: Rule = lines.length === 1 ? first : join === 'all' ? { all: lines } : { any: lines };
  return not ? { not: rule } : rule;
}

export function mapRule(rule: Rule, change: (leaf: Leaf) => Leaf): Rule {
  if ('all' in rule) return { all: rule.all.map((one) => mapRule(one, change)) };
  if ('any' in rule) return { any: rule.any.map((one) => mapRule(one, change)) };
  if ('not' in rule) return { not: mapRule(rule.not, change) };
  return change(rule);
}

export function ruleUses(rule: Rule): string[] {
  const out: string[] = [];
  mapRule(rule, (leaf) => {
    out.push(leaf.question);
    return leaf;
  });
  return out;
}

const ANSWERED: How[] = ['answered', 'not_answered'];
const SAME: How[] = [...ANSWERED, 'equals', 'not_equals'];
const ORDER: How[] = [...SAME, 'above', 'at_least', 'below', 'at_most'];
const HOWS: { [type in QuestionType]?: How[] } = {
  ...{ integer: ORDER, decimal: ORDER, rating: ORDER, calculated: ORDER, date: ORDER, time: ORDER },
  ...{ short_text: SAME, long_text: SAME, yes_no: SAME, consent: SAME, single_select: SAME },
  multiple_select: [...ANSWERED, 'includes'],
};
/** The comparisons that make sense for this question. An answer that identifies is never compared. */
export const howsFor = (one?: { type: QuestionType; identifier?: boolean }): How[] =>
  (one && !one.identifier && HOWS[one.type]) || ANSWERED;
export const needsValue = (how: How) => !ANSWERED.includes(how);

// Calculations

/** A question by its short name, or a fixed number. */
export type Term = { answer: string } | { number: number };
export type SumKind = 'years' | 'add' | 'subtract' | 'multiply' | 'divide' | 'count_of' | 'sum_of';
export type SimpleSum = {
  kind: SumKind;
  terms: Term[];
  /** For the years between two dates: up to today, unless a second date is named. */
  today?: boolean;
  /** For a share: out of 100. */
  percent?: boolean;
  /** How many decimal places it is rounded to. */
  places?: number;
};

const isTerm = (sum: Sum): sum is Term => 'answer' in sum || 'number' in sum;
const terms = (kind: SumKind, list: Sum[], count?: number): SimpleSum | undefined =>
  list.every(isTerm) && (count === undefined || list.length === count)
    ? { kind, terms: list }
    : undefined;

export function toSimpleSum(sum: Sum): SimpleSum | undefined {
  if ('round' in sum) {
    const [inner, places] = sum.round;
    const simple = toSimpleSum(inner);
    const fits = simple && simple.places === undefined && places >= 0 && places <= 6;
    return fits ? { ...simple, places } : undefined;
  }
  if ('years_between' in sum) {
    const [from, to] = sum.years_between;
    if (!('answer' in from)) return undefined;
    if ('today' in to) return { kind: 'years', terms: [from], today: true };
    return 'answer' in to ? { kind: 'years', terms: [from, to] } : undefined;
  }
  if ('count_of' in sum) return { kind: 'count_of', terms: [{ answer: sum.count_of }] };
  if ('sum_of' in sum)
    return { kind: 'sum_of', terms: sum.sum_of.map((answer) => ({ answer })) as Term[] };
  if ('add' in sum) return terms('add', sum.add);
  if ('subtract' in sum) return terms('subtract', sum.subtract, 2);
  if ('divide' in sum) return terms('divide', sum.divide, 2);
  if ('multiply' in sum) {
    const [first, second, more] = sum.multiply;
    if (first && 'divide' in first && second && 'number' in second && second.number === 100) {
      const share = more ? undefined : terms('divide', first.divide, 2);
      return share && { ...share, percent: true };
    }
    return terms('multiply', sum.multiply);
  }
  return undefined;
}

const NONE: Term = { answer: '' };
export function fromSimpleSum({ kind, terms, today, percent, places }: SimpleSum): Sum {
  const [first = NONE, second = NONE] = terms;
  const name = (term: Term) => ('answer' in term ? term.answer : '');
  const plain = (): Sum => {
    if (kind === 'years') return { years_between: [first, today ? { today: true } : second] };
    if (kind === 'count_of') return { count_of: name(first) };
    if (kind === 'sum_of') return { sum_of: [name(first), name(second)] };
    if (kind === 'add') return { add: terms.length ? terms : [NONE] };
    if (kind === 'multiply') return { multiply: terms.length ? terms : [NONE] };
    if (kind === 'subtract') return { subtract: [first, second] };
    const share: Sum = { divide: [first, second] };
    return percent ? { multiply: [share, { number: 100 }] } : share;
  };
  return places === undefined ? plain() : { round: [plain(), places] };
}

/** Another way of working it out keeps the questions that still fit. */
export function changeSumKind(from: SimpleSum | undefined, kind: SumKind): SimpleSum {
  const NUMBERS: SumKind[] = ['add', 'subtract', 'multiply', 'divide'];
  const keep = from && NUMBERS.includes(from.kind) && NUMBERS.includes(kind) ? from.terms : [];
  const blank = (n: number) => Array.from({ length: Math.max(0, n - keep.length) }, () => NONE);
  const rounding = from?.places === undefined ? {} : { places: from.places };
  if (kind === 'years') return { kind, terms: [NONE], today: true };
  if (kind === 'count_of') return { kind, terms: [NONE] };
  if (kind === 'sum_of') return { kind, terms: [NONE, NONE], ...rounding };
  const all = [...keep, ...blank(2)];
  const two = kind === 'subtract' || kind === 'divide';
  return { kind, terms: two ? all.slice(0, 2) : all, ...rounding };
}

/** Gives every short name in a calculation another one. */
export function mapSum(sum: Sum, name: (key: string) => string): Sum {
  const all = (list: Sum[]) => list.map((one) => mapSum(one, name));
  if ('answer' in sum) return { answer: name(sum.answer) };
  if ('count_of' in sum) return { count_of: name(sum.count_of) };
  if ('sum_of' in sum) return { sum_of: [name(sum.sum_of[0]), name(sum.sum_of[1])] };
  if ('round' in sum) return { round: [mapSum(sum.round[0], name), sum.round[1]] };
  if ('years_between' in sum) {
    const [from, to] = sum.years_between;
    return { years_between: [mapSum(from, name), mapSum(to, name)] };
  }
  if ('add' in sum) return { add: all(sum.add) };
  if ('subtract' in sum) return { subtract: all(sum.subtract) };
  if ('multiply' in sum) return { multiply: all(sum.multiply) };
  if ('divide' in sum) return { divide: all(sum.divide) };
  return sum;
}
export function sumUses(sum: Sum, key: string): boolean {
  let found = false;
  mapSum(sum, (one) => {
    found ||= one === key;
    return one;
  });
  return found;
}
