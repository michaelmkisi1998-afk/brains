import { afterEach, beforeEach, expect, test, vi } from 'vitest';
import { Refusal } from './api';
import {
  addItem,
  addOptions,
  addPart,
  changeType,
  move,
  moveOption,
  moveTo,
  remove,
  setOptionLabel,
} from './form-change';
import { Desk } from './form-desk';
import { fromSimple, fromSimpleSum, toSimple, toSimpleSum } from './form-logic';
import {
  before,
  everyItem,
  findKey,
  type Model,
  rename,
  setLabel,
  suggestKey,
  toModel,
  toText,
  usesOf,
} from './form-model';
import { finder, ruleInWords, sumInWords } from './form-words';
import { type DraftGot, type FormText, type Rule, type Sum, sameForm } from './forms';
import { answer, dateHere, END, lookAtForm, NOTHING, stepsOf } from './respond';
import { Saver } from './saver';

const DEEP: Rule = {
  any: [
    {
      all: [
        { question: 'age', is: 'at_least', value: 18 },
        { not: { question: 'sex', is: 'answered' } },
      ],
    },
    { question: 'sex', is: 'equals', value: 'female' },
  ],
};
const text = (): FormText => ({
  title: 'Water',
  serves: { age: ['v1'], height: ['v2'] },
  definition: {
    languages: ['en'],
    sections: [
      {
        title: { en: 'About you' },
        questions: [
          { key: 'age', type: 'integer', label: { en: 'Age' }, constraints: { min: 0, max: 120 } },
          {
            key: 'sex',
            type: 'single_select',
            label: { en: 'Sex' },
            options: [
              { value: 'female', label: { en: 'Female' } },
              { value: 'male', label: { en: 'Male' } },
            ],
          },
          {
            key: 'children',
            type: 'repeat_group',
            label: { en: 'Children' },
            questions: [
              { key: 'height', type: 'decimal', label: { en: 'Height' } },
              { key: 'note', type: 'short_text', label: { en: 'Note' } },
            ],
          },
        ],
      },
      {
        title: { en: 'More' },
        relevance: DEEP,
        questions: [
          {
            key: 'mean',
            type: 'calculated',
            label: { en: 'Mean height' },
            calculation: {
              round: [
                { divide: [{ sum_of: ['children', 'height'] }, { count_of: 'children' }] },
                1,
              ],
            },
          },
        ],
      },
    ],
  },
});
const keys = (model: Model) => everyItem(model).map(({ item }) => item.key);
const id = (model: Model, key: string) => findKey(model, key)?.id ?? '';

test('a form comes back from the workbench as it went in', () => {
  expect(toText(toModel(text()))).toEqual(text());
});

test('a new short name changes in every rule and calculation, however deep', () => {
  let model = toModel(text());
  model = rename(model, id(model, 'age'), 'years');
  model = rename(model, id(model, 'height'), 'cm');
  model = rename(model, id(model, 'children'), 'kids');
  const { definition, serves } = toText(model);
  expect(JSON.stringify(definition)).not.toMatch(/"age"|"height"|"children"/);
  expect(definition.sections[1]?.relevance).toEqual({
    any: [
      {
        all: [
          { question: 'years', is: 'at_least', value: 18 },
          { not: { question: 'sex', is: 'answered' } },
        ],
      },
      { question: 'sex', is: 'equals', value: 'female' },
    ],
  });
  expect(definition.sections[1]?.questions[0]?.calculation).toEqual({
    round: [{ divide: [{ sum_of: ['kids', 'cm'] }, { count_of: 'kids' }] }, 1],
  });
  expect(serves).toEqual({ years: ['v1'], cm: ['v2'] });
  expect(usesOf(model, 'kids')).toBe(1);
  expect(usesOf(model, 'sex')).toBe(1);
});

test('a short name is suggested from the words, and is never taken twice', () => {
  expect(suggestKey('How many people live in this household?', [])).toBe('people_live_household');
  expect(suggestKey('Unaishi wapi?', ['unaishi_wapi'])).toBe('unaishi_wapi_2');
  expect(suggestKey('What is your?', [])).toBe('what_is_your');
  expect(suggestKey('2024 harvest', [])).toBe('question_2024_harvest');
  expect(suggestKey('昨年', [])).toBe('question');
  expect(suggestKey('Élevé à Dodoma', [])).toBe('eleve_dodoma');
  const long = suggestKey('Internationalisation responsibilities notwithstanding', []);
  expect(long).toMatch(/^[a-z][a-z0-9_]{0,31}$/);
});

test('only a question that is new here takes its short name from its words', () => {
  let model = toModel(text());
  model = setLabel(model, id(model, 'age'), 'en', 'Age in full years');
  expect(keys(model)).toContain('age');
  const [added, made] = addItem(model, id(model, 'age'), 'short_text');
  expect(keys(setLabel(added, made, 'en', 'Village name'))[1]).toBe('village_name');
});

test('rules follow the value of a choice that is new here', () => {
  let model = toModel(text());
  const sex = id(model, 'sex');
  const [next, option = ''] = addOptions(model, sex, undefined, ['Other']);
  model = {
    ...next,
    sections: next.sections.map((one) => ({
      ...one,
      relevance: { question: 'sex', is: 'equals', value: 'other' },
    })),
  };
  model = setOptionLabel(model, sex, option, 'en', 'Prefer not to say');
  expect(model.sections[1]?.relevance).toMatchObject({ value: 'prefer_not_to_say' });
  expect(findKey(model, 'sex')?.options?.map((one) => one.value)).toEqual([
    'female',
    'male',
    'prefer_not_to_say',
  ]);
  const values = (m: Model) => findKey(m, 'sex')?.options?.map((one) => one.value);
  expect(values(addOptions(model, sex, undefined, ['Male', ''])[0])?.slice(3)).toEqual([
    'male_2',
    'choice_5',
  ]);
  expect(values(moveOption(model, sex, option, -1))?.[1]).toBe('prefer_not_to_say');
});

test('another type keeps only what fits, and gives the rest back', () => {
  const model = toModel(text());
  const sex = id(model, 'sex');
  const after = (type: Parameters<typeof changeType>[2], from = model, of = sex) =>
    changeType(from, of, type);
  const plain = after('short_text');
  expect(toText(plain).definition.sections[0]?.questions[1]).toEqual({
    key: 'sex',
    type: 'short_text',
    label: { en: 'Sex' },
  });
  expect(findKey(after('multiple_select', plain), 'sex')?.options).toHaveLength(2);
  const age = id(model, 'age');
  expect(findKey(after('decimal', model, age), 'age')?.constraints).toEqual({ min: 0, max: 120 });
  const dated = after('date', model, age);
  expect(findKey(dated, 'age')?.constraints).toBeUndefined();
  expect(findKey(after('integer', dated, age), 'age')?.constraints).toEqual({ min: 0, max: 120 });
  expect(findKey(after('rating', model, age), 'age')?.constraints).toEqual({ min: 1, max: 5 });
  // What stood inside a group is neither served nor lost.
  const text_ = after('long_text', model, id(model, 'children'));
  expect(toText(text_).serves).toEqual({ age: ['v1'] });
  expect(keys(after('repeat_group', text_, id(model, 'children')))).toEqual(keys(model));
});

test('a question put back into a group gets another short name if its own was taken', () => {
  let model = toModel(text());
  const group = id(model, 'children');
  model = changeType(model, group, 'short_text');
  model = rename(model, id(model, 'age'), 'height');
  expect(keys(changeType(model, group, 'repeat_group'))).toContain('height_2');
});

test('moving goes one step at a time, out of a group and into the next section', () => {
  const model = toModel(text());
  expect(keys(move(model, id(model, 'sex'), -1)).slice(0, 2)).toEqual(['sex', 'age']);
  expect(move(model, id(model, 'age'), -1)).toBe(model);
  const out = move(model, id(model, 'height'), -1);
  expect(out.sections[0]?.questions.map((one) => one.key)).toEqual([
    ...['age', 'sex', 'height', 'children'],
  ]);
  const next = move(model, id(model, 'children'), 1);
  expect(next.sections[1]?.questions.map((one) => one.key)).toEqual(['children', 'mean']);
  expect(move(model, model.sections[1]?.id ?? '', -1).sections[0]?.title.en).toBe('More');
  const inside = moveTo(model, id(model, 'sex'), id(model, 'children'));
  expect(findKey(inside, 'children')?.questions?.map((one) => one.key)).toEqual([
    ...['height', 'note', 'sex'],
  ]);
  expect(keys(remove(model, id(model, 'children')))).toEqual(['age', 'sex', 'mean']);
});

test('a group is never put inside a group', () => {
  const model = toModel(text());
  const [next, made] = addItem(model, id(model, 'height'), 'repeat_group');
  expect(next.sections[0]?.questions.at(-1)?.id).toBe(made);
  const [more, part] = addPart(model);
  expect(moveTo(more, id(model, 'children'), part).sections[2]?.questions).toHaveLength(1);
});

test('a rule can look only at what stands before it, and in its own group', () => {
  const model = toModel(text());
  const seen = (key: string) => before(model, id(model, key)).map((one) => one.key);
  expect(seen('age')).toEqual([]);
  expect(seen('note')).toEqual(['age', 'sex', 'height']);
  expect(seen('mean')).toEqual(['age', 'sex', 'children']);
});

test('a rule that is too deep to edit is left alone, and is said in words', () => {
  expect(toSimple(DEEP)).toBeUndefined();
  const { definition } = text();
  expect(ruleInWords(DEEP, finder(definition), 'en')).toBe(
    '(“Age” is at least 18 and not (“Sex” is answered)) or “Sex” is “Female”',
  );
  const leaf = { question: 'age', is: 'above' as const, value: 5 };
  for (const rule of [leaf, { not: leaf }, { not: { any: [leaf, leaf] } }, { all: [leaf, leaf] }]) {
    const simple = toSimple(rule as Rule);
    expect(simple && fromSimple(simple)).toEqual(rule);
  }
});

test('the usual calculations can be edited, and the others are left alone', () => {
  const [a, b] = [{ answer: 'a' }, { answer: 'b' }];
  const usual: Sum[] = [
    { years_between: [a, { today: true }] },
    { years_between: [a, b] },
    { add: [a, b, { number: 2 }] },
    { subtract: [a, b] },
    { round: [{ divide: [a, b] }, 2] },
    { round: [{ multiply: [{ divide: [a, b] }, { number: 100 }] }, 0] },
    { count_of: 'g' },
    { sum_of: ['g', 'a'] },
  ];
  for (const sum of usual) {
    const simple = toSimpleSum(sum);
    expect(simple && fromSimpleSum(simple)).toEqual(sum);
  }
  const { definition } = text();
  const deep = definition.sections[1]?.questions[0]?.calculation as Sum;
  expect(toSimpleSum(deep)).toBeUndefined();
  expect(toSimpleSum({ subtract: [a, b, a] })).toBeUndefined();
  expect(sumInWords(deep, finder(definition), 'en')).toBe(
    '(the total of “Height” over all of “Children”) ÷ (how many “Children”), rounded to 1 decimal place',
  );
});

test('two forms are the same whatever the order of names, but "no" is not nothing', () => {
  const other = text();
  other.definition = { ...other.definition, gps_enabled: false, consent_text: {} };
  expect(sameForm(text(), other)).toBe(true);
  const ask = (value?: boolean) => {
    const one = text();
    const rule = {
      question: 'x',
      is: 'equals' as const,
      ...(value === undefined ? {} : { value }),
    };
    if (one.definition.sections[1]) one.definition.sections[1].relevance = rule;
    return one;
  };
  expect(sameForm(ask(false), ask())).toBe(false);
});

// The desk and the saver together

let version = 1;
let kept = text();
let busy = 0;
let most = 0;
let writes = 0;
const got = (): DraftGot => ({
  row_version: version,
  updated_at: 't',
  text: structuredClone(kept),
});
const site = {
  read: async () => got(),
  write: async (next: FormText, over: number) => {
    writes += 1;
    busy += 1;
    most = Math.max(most, busy);
    await new Promise((done) => setTimeout(done, 3000)); // A large form takes seconds.
    busy -= 1;
    if (over !== version) throw new Refusal('changed_elsewhere', 412, '', '', '');
    kept = structuredClone(next);
    version += 1;
    return got();
  },
};
const open = () =>
  new Saver<DraftGot, FormText>(
    got(),
    site.read,
    site.write,
    { keep: async () => {}, drop: async () => {} },
    undefined,
    { of: (one) => one.text, same: sameForm, pause: 2000 },
  );
beforeEach(() => {
  vi.useFakeTimers();
  [version, kept, busy, most, writes] = [1, text(), 0, 0, 0];
});
afterEach(() => {
  vi.useRealTimers();
});

const type = (desk: Desk, words: string) => {
  const age = id(desk.look.model, 'age');
  for (let n = 1; n <= words.length; n++)
    desk.change((now) => setLabel(now, age, 'en', words.slice(0, n)), `label-${age}`);
};

test('a slow save never meets another one, and what was typed meanwhile goes after it', async () => {
  const saver = open();
  const desk = new Desk(saver);
  type(desk, 'How old');
  await vi.advanceTimersByTimeAsync(2500);
  type(desk, 'How old are you?');
  await vi.advanceTimersByTimeAsync(20_000);
  expect(kept.definition.sections[0]?.questions[0]?.label.en).toBe('How old are you?');
  expect([most, writes, saver.dirty]).toEqual([1, 2, false]);
  saver.stop();
});

test('typing in one field is one step back, and a removed question returns with everything', async () => {
  const saver = open();
  const desk = new Desk(saver);
  type(desk, 'Years');
  desk.change((now) => remove(now, id(now, 'children')));
  desk.undo();
  expect(keys(desk.look.model)).toContain('note');
  expect(desk.look.model.sections[0]?.questions[0]?.label.en).toBe('Years');
  desk.undo();
  expect(toText(desk.look.model)).toEqual(text());
  expect([desk.look.canUndo, desk.look.canRedo]).toEqual([false, true]);
  desk.redo();
  expect(desk.look.model.sections[0]?.questions[0]?.label.en).toBe('Years');
  await vi.advanceTimersByTimeAsync(10_000);
  expect(kept.definition.sections[0]?.questions[0]?.label.en).toBe('Years');
  saver.stop();
});

test('a change made elsewhere replaces nothing until the person has chosen', async () => {
  const saver = open();
  const desk = new Desk(saver);
  const other = text();
  other.title = 'Water and wells';
  [kept, version] = [other, 5];
  type(desk, 'Years');
  await vi.advanceTimersByTimeAsync(6000);
  expect(saver.look.clash?.text.title).toBe('Water and wells');
  expect(desk.look.model.sections[0]?.questions[0]?.label.en).toBe('Years');
  const age = id(desk.look.model, 'age');
  saver.takeTheirs();
  expect(desk.look.model.title).toBe('Water and wells');
  expect(id(desk.look.model, 'age')).toBe(age);
  expect(desk.look.canUndo).toBe(false);
  saver.stop();
});

test('a respondent is asked each question in turn, and each row of a group', () => {
  const { definition } = text();
  const today = dateHere(new Date(2026, 11, 30));
  expect(today).toBe('2026-12-30');
  const paths = (filled = NOTHING) =>
    stepsOf(definition, lookAtForm(definition, filled, today)).map((one) => one.path);
  expect(paths()).toEqual(['age', 'sex', 'children']);
  const [, , group] = stepsOf(definition, lookAtForm(definition, NOTHING, today));
  if (!group) throw new Error('No group');
  const two = answer(NOTHING, group, [{}, {}]);
  expect(paths(two)).toEqual([
    ...['age', 'sex', 'children', 'children[0].height', 'children[0].note'],
    ...['children[1].height', 'children[1].note'],
  ]);
  const second = stepsOf(definition, lookAtForm(definition, two, today))[5];
  if (!second) throw new Error('No second row');
  expect(answer(two, second, 1.2).answers.children).toEqual([{}, { height: 1.2 }]);
  expect(paths({ ...two, at: END })).toHaveLength(7);
});
