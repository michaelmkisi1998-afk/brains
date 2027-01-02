import { mapRule, mapSum, ruleUses, sumUses } from './form-logic';
import type { Definition, FormText, Limits, QuestionText, Rule, Sum, Titles } from './forms';

/**
 * The form while it is being built. Every part has a name of its own here that never changes, so
 * a new short name or a new place does not make it another part. The server never sees that name.
 */
export type Option = {
  id: string;
  value: string;
  label: Titles;
  /** Made on this page, so its value still follows its words. */
  fresh?: boolean;
};
export type Item = Omit<QuestionText, 'options' | 'questions'> & {
  id: string;
  fresh?: boolean;
  options?: Option[];
  questions?: Item[];
  serves: string[];
  /** What another type had, in case the person goes back to it. */
  aside?: Aside;
};
export type Aside = {
  options?: Option[];
  questions?: Item[];
  calculation?: Sum;
  limits?: { [family: string]: Limits | undefined };
};
export type Part = { id: string; title: Titles; relevance?: Rule | null; questions: Item[] };
export type Model = Omit<Definition, 'sections'> & { title: string; sections: Part[] };

let last = 0;
export const newId = () => `n${++last}`;

/** `known` is what stood here before, so that the chosen question stays the chosen one. */
export function toModel({ title, definition, serves }: FormText, known?: Model): Model {
  const ids = new Map(known && everyItem(known).map(({ item }) => [item.key, item.id]));
  const item = ({ options, questions, ...rest }: QuestionText): Item => ({
    ...rest,
    id: ids.get(rest.key) ?? newId(),
    serves: serves[rest.key] ?? [],
    ...(options?.length ? { options: options.map((o) => ({ ...o, id: newId() })) } : {}),
    ...(questions?.length ? { questions: questions.map(item) } : {}),
  });
  return {
    ...definition,
    title,
    sections: definition.sections.map((one, n) => ({
      ...one,
      id: known?.sections[n]?.id ?? newId(),
      questions: one.questions.map(item),
    })),
  };
}

export function toText({ title, sections, ...head }: Model): FormText {
  const serves: FormText['serves'] = {};
  const question = ({ id: _, fresh, aside, serves: parts, ...rest }: Item): QuestionText => {
    if (parts.length) serves[rest.key] = parts;
    const { options, questions, ...plain } = rest;
    return {
      ...plain,
      ...(options ? { options: options.map(({ value, label }) => ({ value, label })) } : {}),
      ...(questions ? { questions: questions.map(question) } : {}),
    };
  };
  const definition = {
    ...head,
    sections: sections.map(({ id: _, ...one }) => ({
      ...one,
      questions: one.questions.map(question),
    })),
  };
  return { title, definition, serves };
}

// Finding

type Place = { item: Item; section: Part; group?: Item };
export function everyItem(model: Model): Place[] {
  return model.sections.flatMap((section) =>
    section.questions.flatMap((item): Place[] => [
      { item, section },
      ...(item.questions ?? []).map((child) => ({ item: child, section, group: item })),
    ]),
  );
}
export const findItem = (model: Model, id: string) =>
  everyItem(model).find(({ item }) => item.id === id);
export const findKey = (model: Model, key: string) =>
  everyItem(model).find(({ item }) => item.key === key)?.item;

/** What a rule here can look at: the questions before it, and inside a group its own row too. */
export function before(model: Model, id: string): Item[] {
  const out: Item[] = [];
  for (const section of model.sections) {
    if (section.id === id) return out;
    for (const item of section.questions) {
      if (item.id === id) return out;
      const at = item.questions?.findIndex((child) => child.id === id) ?? -1;
      if (at >= 0) return [...out, ...(item.questions ?? []).slice(0, at)];
      out.push(item);
    }
  }
  return out;
}

/** How many rules and calculations look at this question. */
export function usesOf(model: Model, key: string): number {
  const rules = [...model.sections, ...everyItem(model).map(({ item }) => item)];
  return (
    rules.filter(({ relevance }) => relevance && ruleUses(relevance).includes(key)).length +
    everyItem(model).filter(({ item }) => item.calculation && sumUses(item.calculation, key)).length
  );
}

// Changing

type Change<T> = (one: T) => T;
const inside = (items: Item[], change: Change<Item>): Item[] =>
  items.map((item) => {
    const next = change(item);
    return next.questions ? { ...next, questions: next.questions.map(change) } : next;
  });
const everywhere = (model: Model, change: Change<Item>): Model => ({
  ...model,
  sections: model.sections.map((one) => ({ ...one, questions: inside(one.questions, change) })),
});
export const editItem = (model: Model, id: string, change: Change<Item>): Model =>
  everywhere(model, (item) => (item.id === id ? change(item) : item));
export const editPart = (model: Model, id: string, change: Change<Part>): Model => ({
  ...model,
  sections: model.sections.map((one) => (one.id === id ? change(one) : one)),
});

export const slug = (text: string) =>
  text
    .normalize('NFD')
    .replace(/\p{M}/gu, '')
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, '_')
    .replace(/^_|_$/g, '');
export function unique(wanted: string, taken: Set<string>, most: number): string {
  let name = wanted.slice(0, most);
  for (let n = 2; taken.has(name); n++) name = `${wanted.slice(0, most - 5)}_${n}`;
  return name;
}

export const KEY = /^[a-z][a-z0-9_]{0,31}$/;
const FILLER = new Set(
  'a an and any are at be been did do does for from had has have how i in is it many much of on or please that the their there these this those to was were what when where which who will with would you your'.split(
    ' ',
  ),
);
/** "How many people live in this household?" becomes "people_live_household". */
export function suggestKey(label: string, taken: Iterable<string>): string {
  const all = slug(label).split('_');
  const telling = all.filter((word) => !FILLER.has(word));
  let name = '';
  for (const word of (telling.length ? telling : all).slice(0, 4)) {
    if (name && name.length + word.length >= 30) break;
    name = name ? `${name}_${word}` : word;
  }
  if (!/^[a-z]/.test(name)) name = `question${name && `_${name}`}`;
  return unique(name, new Set(taken), 32);
}
export const keysOf = (model: Model, but?: string) =>
  everyItem(model).flatMap(({ item }) => (item.id === but ? [] : [item.key]));

/** Every rule and calculation that uses the old name uses the new one from now on. */
export function rename(model: Model, id: string, key: string): Model {
  const old = findItem(model, id)?.item.key;
  if (old === undefined || old === key) return model;
  const name = (one: string) => (one === old ? key : one);
  return withRules(
    editItem(model, id, (item) => ({ ...item, key })),
    (rule) => mapRule(rule, (leaf) => ({ ...leaf, question: name(leaf.question) })),
    (sum) => mapSum(sum, name),
  );
}
export function withRules(model: Model, rule: Change<Rule>, sum: Change<Sum>): Model {
  const changed = everywhere(model, (item) => ({
    ...item,
    ...(item.relevance ? { relevance: rule(item.relevance) } : {}),
    ...(item.calculation ? { calculation: sum(item.calculation) } : {}),
  }));
  return {
    ...changed,
    sections: changed.sections.map((one) =>
      one.relevance ? { ...one, relevance: rule(one.relevance) } : one,
    ),
  };
}

/** Without words, the language is left out. */
export const putWords = (
  words: Titles | null | undefined,
  language: string,
  text: string,
): Titles => {
  const { [language]: _, ...rest } = words ?? {};
  return text ? { ...rest, [language]: text } : rest;
};
/** A new question takes its short name from its words. One that was saved before keeps its own. */
export function setLabel(model: Model, id: string, language: string, text: string): Model {
  const next = editItem(model, id, (item) => ({
    ...item,
    label: putWords(item.label, language, text),
  }));
  const fresh = findItem(model, id)?.item.fresh;
  if (!fresh || language !== model.languages[0] || !text.trim()) return next;
  return rename(next, id, suggestKey(text, keysOf(model, id)));
}
