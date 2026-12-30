import { mapRule } from './form-logic';
import {
  type Aside,
  editItem,
  editPart,
  everyItem,
  findItem,
  type Item,
  keysOf,
  type Model,
  newId,
  type Option,
  type Part,
  putWords,
  slug,
  unique,
  withRules,
} from './form-model';
import type { QuestionType } from './forms';

/** What the server takes at most. */
export const MOST = { sections: 60, questions: 500, options: 300, optionsInAll: 5000 };

// Choices

export function setOptionLabel(
  model: Model,
  id: string,
  option: string,
  language: string,
  text: string,
): Model {
  const next = editItem(model, id, (item) => ({
    ...item,
    options: item.options?.map((one) =>
      one.id === option ? { ...one, label: putWords(one.label, language, text) } : one,
    ),
  }));
  const one = findItem(model, id)?.item.options?.find((o) => o.id === option);
  if (!one?.fresh || language !== model.languages[0] || !slug(text)) return next;
  const taken = findItem(model, id)?.item.options?.filter((o) => o !== one) ?? [];
  return setOptionValue(
    next,
    id,
    option,
    unique(slug(text), new Set(taken.map((o) => o.value)), 60),
  );
}

/** Rules that look for this choice go on looking for it. */
export function setOptionValue(model: Model, id: string, option: string, value: string): Model {
  const item = findItem(model, id)?.item;
  const old = item?.options?.find((one) => one.id === option)?.value;
  if (!item || old === undefined || old === value) return model;
  const next = editItem(model, id, (one) => ({
    ...one,
    options: one.options?.map((o) => (o.id === option ? { ...o, value } : o)),
  }));
  return withRules(
    next,
    (rule) =>
      mapRule(rule, (leaf) =>
        leaf.question === item.key && leaf.value === old ? { ...leaf, value } : leaf,
      ),
    (sum) => sum,
  );
}

/** Adds these after the choice named, or at the end. Gives the last one that was added. */
export function addOptions(
  model: Model,
  id: string,
  after: string | undefined,
  labels: string[],
): [Model, string | undefined] {
  const language = model.languages[0] ?? 'en';
  const inAll = everyItem(model).reduce((n, { item }) => n + (item.options?.length ?? 0), 0);
  let added: string | undefined;
  const next = editItem(model, id, (item) => {
    const options = [...(item.options ?? [])];
    let at = after ? options.findIndex((one) => one.id === after) + 1 : options.length;
    const room = Math.min(MOST.options - options.length, MOST.optionsInAll - inAll);
    for (const label of labels.slice(0, Math.max(0, room))) {
      const taken = new Set(options.map((one) => one.value));
      let value = unique(slug(label), taken, 60);
      for (let n = options.length + 1; !slug(label) && (!value || taken.has(value)); n++)
        value = `choice_${n}`;
      added = newId();
      const words = label ? { [language]: label.slice(0, 500) } : {};
      options.splice(at++, 0, { id: added, value, label: words, fresh: true });
    }
    return { ...item, options };
  });
  return [next, added];
}

const swap = <T>(list: T[], from: number, to: number): T[] => {
  const next = [...list];
  const [one] = next.splice(from, 1);
  if (one !== undefined) next.splice(to, 0, one);
  return next;
};
export const moveOption = (model: Model, id: string, option: string, step: number): Model =>
  editItem(model, id, (item) => {
    const options = item.options ?? [];
    const at = options.findIndex((one) => one.id === option);
    if (at < 0 || at + step < 0 || at + step >= options.length) return item;
    return { ...item, options: swap(options, at, at + step) };
  });

// Types

export const FAMILY: { [type in QuestionType]?: string } = {
  integer: 'number',
  decimal: 'number',
  rating: 'rating',
  date: 'date',
  time: 'time',
  multiple_select: 'choices',
  repeat_group: 'rows',
  short_text: 'text',
  long_text: 'text',
};
export const isChoosing = (type: QuestionType) =>
  type === 'single_select' || type === 'multiple_select';

/** Only what fits the new type stays. The rest is put aside, and comes back with its type. */
export function changeType(model: Model, id: string, type: QuestionType): Model {
  return editItem(model, id, (item) => {
    if (item.type === type) return item;
    const { options, questions, calculation, constraints, required, identifier, ...same } = item;
    const [from, to] = [FAMILY[item.type], FAMILY[type]];
    const aside: Aside = {
      ...item.aside,
      ...(options?.length ? { options } : {}),
      ...(questions?.length ? { questions } : {}),
      ...(calculation ? { calculation } : {}),
      limits: { ...item.aside?.limits, ...(from ? { [from]: constraints ?? undefined } : {}) },
    };
    const limits = to && (aside.limits?.[to] ?? (type === 'rating' ? { min: 1, max: 5 } : null));
    const taken = new Set(keysOf(model));
    return {
      ...same,
      type,
      aside,
      ...(limits ? { constraints: limits } : {}),
      ...(isChoosing(type) ? { options: aside.options ?? [] } : {}),
      ...(type === 'repeat_group'
        ? {
            questions: (aside.questions ?? []).map((one) =>
              // Another question may have taken its short name in the meantime.
              !taken.has(one.key) || questions?.includes(one)
                ? one
                : { ...one, key: unique(one.key, taken, 32) },
            ),
          }
        : {}),
      ...(type === 'calculated' && aside.calculation ? { calculation: aside.calculation } : {}),
      ...(required && type !== 'calculated' ? { required } : {}),
      ...(identifier && type !== 'repeat_group' && type !== 'consent' ? { identifier } : {}),
    };
  });
}
/** What the new type does not use, so that the page can say so. */
export const losesPieces = (item: Item, type: QuestionType) => ({
  options: !!item.options?.length && !isChoosing(type),
  questions: !!item.questions?.length && type !== 'repeat_group',
  calculation: !!item.calculation && type !== 'calculated',
});

// Adding, moving, removing

/** After this question, or at the end of this section or repeat group. */
export function addItem(model: Model, where: string, type: QuestionType): [Model, string] {
  const taken = new Set(keysOf(model));
  let n = taken.size + 1;
  while (taken.has(`question_${n}`)) n++;
  const item: Item = {
    id: newId(),
    key: `question_${n}`,
    type,
    label: {},
    serves: [],
    fresh: true,
  };
  if (type === 'rating') item.constraints = { min: 1, max: 5 };
  const next = isChoosing(type)
    ? { ...item, options: [1, 2].map((v) => blankOption(v)) }
    : type === 'repeat_group'
      ? { ...item, questions: [] }
      : item;
  return [insert(model, where, next), item.id];
}
const blankOption = (n: number): Option => ({
  id: newId(),
  value: `choice_${n}`,
  label: {},
  fresh: true,
});

function insert(model: Model, where: string, item: Item): Model {
  const after = (list: Item[]): Item[] => {
    const at = list.findIndex((one) => one.id === where);
    if (at >= 0) return [...list.slice(0, at + 1), item, ...list.slice(at + 1)];
    return list.map((one) => (one.questions ? { ...one, questions: after(one.questions) } : one));
  };
  const place = findItem(model, where);
  if (place?.item.type === 'repeat_group' && item.type !== 'repeat_group') {
    return editItem(model, where, (one) => ({
      ...one,
      questions: [...(one.questions ?? []), item],
    }));
  }
  // A group cannot stand inside a group.
  if (place?.group && item.type === 'repeat_group') return insert(model, place.section.id, item);
  return {
    ...model,
    sections: model.sections.map((one) => ({
      ...one,
      questions: one.id === where ? [...one.questions, item] : after(one.questions),
    })),
  };
}

export function addPart(model: Model): [Model, string] {
  const part: Part = { id: newId(), title: {}, questions: [] };
  return [{ ...model, sections: [...model.sections, part] }, part.id];
}

export const remove = (model: Model, id: string): Model => ({
  ...model,
  sections: model.sections
    .filter((one) => one.id !== id)
    .map((one) => ({
      ...one,
      questions: one.questions
        .filter((item) => item.id !== id)
        .map((item) =>
          item.questions
            ? { ...item, questions: item.questions.filter((child) => child.id !== id) }
            : item,
        ),
    })),
});

/** One step up or down. From the end of a section it goes on into the next one. */
export function move(model: Model, id: string, step: 1 | -1): Model {
  const part = model.sections.findIndex((one) => one.id === id);
  if (part >= 0) {
    if (part + step < 0 || part + step >= model.sections.length) return model;
    return { ...model, sections: swap(model.sections, part, part + step) };
  }
  const place = findItem(model, id);
  if (!place) return model;
  const { item, section, group } = place;
  const list = group ? (group.questions ?? []) : section.questions;
  const at = list.indexOf(item);
  if (at + step >= 0 && at + step < list.length) {
    const questions = swap(list, at, at + step);
    return group
      ? editItem(model, group.id, (one) => ({ ...one, questions }))
      : editPart(model, section.id, (one) => ({ ...one, questions }));
  }
  if (group) {
    // Out of the group, to the place just before or after it.
    const outer = section.questions.indexOf(group) + (step > 0 ? 1 : 0);
    return editPart(remove(model, id), section.id, (one) => ({
      ...one,
      questions: one.questions.toSpliced(outer, 0, item),
    }));
  }
  const next = model.sections[model.sections.indexOf(section) + step];
  if (!next) return model;
  return editPart(remove(model, id), next.id, (one) => ({
    ...one,
    questions: step > 0 ? [item, ...one.questions] : [...one.questions, item],
  }));
}

/** To the end of a section or a repeat group. */
export function moveTo(model: Model, id: string, where: string): Model {
  const item = findItem(model, id)?.item;
  return item && id !== where ? insert(remove(model, id), where, item) : model;
}
