import { expect, test } from 'vitest';
import shared from '../../api/modules/instruments/form-cases.json';
import { type Form, isDate, type Json, look } from './form-rules';

const forms = shared.forms as unknown as { [name: string]: Form };

test.each(shared.cases)('the phone agrees with the shared case: $name', (one) => {
  const form = forms[one.form] as Form;
  const seen = look(form, one.answers as Json, one.consent, shared.today);
  expect(seen.visible).toEqual(one.visible);
  // As text, because the order counts, and so does the difference between 0 and -0.
  expect(JSON.stringify(seen.values)).toBe(JSON.stringify(one.values));
  expect(seen.faults).toStrictEqual(one.faults);
});

test('only real days are dates', () => {
  const real = ['2024-02-29', '2000-02-29'];
  const none = ['2100-02-29', '2026-13-01', '2026-04-31', '0000-01-01', '2026-1-1', '2026-01-01\n'];
  expect([...real, ...none].filter(isDate)).toEqual(real);
});
