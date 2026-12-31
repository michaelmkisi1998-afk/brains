import { expect, it } from 'vitest';
import type { Json } from '../../../web/lib/form-rules';
import { lookAtForm } from '../../../web/lib/respond';
import { HOUSE, LIMITS } from './base-for-tests';
import {
  type Definition,
  type Filled,
  filesIn,
  firstFault,
  stamp,
  textOf,
  tooMuch,
} from './record';

const NOW = new Date(2026, 11, 31, 8, 5, 9);
const DRAFT = { id: 'one', form: 'two', started_at: '2026-12-31T08:00:00+03:00' };
const SHA = 'a'.repeat(64);
const yes = (answers: Filled['answers']): Filled => ({ consent: true, answers });

it('writes the time with its distance from UTC', () => {
  const at = (minutes: number) =>
    stamp(Object.assign(new Date(NOW), { getTimezoneOffset: () => minutes }));
  expect(at(-180)).toBe('2026-12-31T08:05:09+03:00');
  expect(at(210)).toBe('2026-12-31T08:05:09-03:30');
  expect(at(0)).toBe('2026-12-31T08:05:09+00:00');
  expect(Date.parse(stamp(NOW))).toBe(NOW.getTime());
});

it('writes only what was asked, and what was worked out', () => {
  const question = (key: string, type: string, more = {}) => ({ key, type, label: {}, ...more });
  const form = {
    languages: ['en'],
    sections: [
      {
        title: {},
        questions: [
          question('has', 'yes_no'),
          question('many', 'integer', {
            relevance: { question: 'has', is: 'equals', value: true },
          }),
          question('born', 'date'),
          question('age', 'calculated', {
            calculation: { years_between: [{ answer: 'born' }, { today: true }] },
          }),
        ],
      },
    ],
  } as unknown as Definition;
  const filled = { consent: null, answers: { has: false, many: 3, born: '2000-12-31' }, at: 'end' };
  expect(JSON.parse(textOf(DRAFT, form, filled, NOW, '1.0.0'))).toEqual({
    ...{ id: 'one', form: 'two', consent: null },
    answers: { has: false, born: '2000-12-31', age: 26 },
    ...{ started_at: DRAFT.started_at, completed_at: stamp(NOW), app_version: '1.0.0' },
  });
});

it('writes no answers after a refusal', () => {
  const refused = { consent: false, answers: { village: 'Bahi' } };
  expect(JSON.parse(textOf(DRAFT, HOUSE, refused, NOW, '1')).answers).toEqual({});
});

it('finds the first question that is not right', () => {
  expect(firstFault(HOUSE, yes({}), NOW)?.path).toBe('village');
  expect(firstFault(HOUSE, yes({ village: 'Bahi', people: [{ face: 'no' }] }), NOW)?.path).toBe(
    'people[0].face',
  );
  expect(firstFault(HOUSE, yes({ village: 'Bahi' }), NOW)).toBeUndefined();
});

it('names every file, once for each question', () => {
  const people: Json[] = [{ face: SHA }, { face: SHA }, null, {}];
  const answers = { village: SHA, picture: SHA, people };
  expect([...filesIn(HOUSE, answers)]).toEqual([`picture ${SHA}`, `face ${SHA}`]);
});

it('says what is too much before the server would', () => {
  const much = (answers: Filled['answers'], limits = {}) =>
    tooMuch(HOUSE, lookAtForm(HOUSE, yes(answers), '2026-12-31'), { ...LIMITS, ...limits });
  const people = (n: number) => ({ village: 'Bahi', people: Array(n).fill({ called: 'x' }) });
  expect([much(people(200)), much(people(201))]).toEqual([undefined, 'group_rows']);
  // Two questions in each row.
  expect(much(people(10), { group_answers: 20 })).toBeUndefined();
  expect(much(people(11), { group_answers: 20 })).toBe('group_answers');
  const faces = [{ face: SHA }, { face: 'b'.repeat(64) }];
  expect(much({ village: 'x', people: faces }, { record_files: 2 })).toBeUndefined();
  expect(much({ village: 'x', people: faces }, { record_files: 1 })).toBe('record_files');
  // Counted in bytes: each of these letters is two.
  expect(much({ village: 'é'.repeat(203_000) })).toBeUndefined();
  expect(much({ village: 'é'.repeat(205_000) })).toBe('record_bytes');
});
