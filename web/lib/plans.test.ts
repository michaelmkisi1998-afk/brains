import { expect, test } from 'vitest';
import { firstAnswers, numberFrom, SIZE_FIELDS, sizeAsked, standing } from './plans';
import { words } from './words';

test('numbers are read the way people type them', () => {
  expect(numberFrom(' 2,5 ')).toBe(2.5);
  expect(numberFrom('10,000')).toBe(10_000);
  expect(numberFrom('-1,500,000.5')).toBe(-1_500_000.5);
  expect(numberFrom('0,125')).toBe(0.125);
  expect(numberFrom('1,00,000')).toBeNaN();
  expect(numberFrom('50%')).toBe(50);
  expect(numberFrom('')).toBeNaN();
  expect(numberFrom('many')).toBeNaN();
});

test('percentages go to the server as parts of one, and empty extras are left out', () => {
  const typed = { ...firstAnswers('one_proportion'), expected: '7', non_response: '10' };
  expect(sizeAsked('one_proportion', typed)).toEqual({
    ask: {
      method: 'one_proportion',
      expected: 0.07,
      margin: 0.05,
      confidence: 0.95,
      non_response: 0.1,
    },
    wrong: [],
  });
});

test('what is no number is named, also in an extra', () => {
  const typed = { ...firstAnswers('one_mean'), deviation: 'x', margin: '2', cluster_size: '2.5' };
  expect(sizeAsked('one_mean', typed).wrong).toEqual(['deviation', 'cluster_size']);
});

test('every question has its words', () => {
  for (const { say } of Object.values(SIZE_FIELDS).flat()) {
    expect(words.size.fields[say], say).toBeDefined();
  }
});

test('the plan that stands is locked and was not replaced', () => {
  const line = (number: number, status: 'draft' | 'locked', replaced: boolean) => ({
    ...{ id: String(number), number, status, replaced },
    ...{ locked_at: null, made_after_data: false },
  });
  const plans = [line(3, 'draft', false), line(2, 'locked', false), line(1, 'locked', true)];
  expect(standing({ plans, changes: [], data_seen: false })?.number).toBe(2);
});
