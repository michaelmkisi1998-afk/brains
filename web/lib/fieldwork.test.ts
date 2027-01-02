import { expect, test } from 'vitest';
import {
  answerText,
  byForm,
  faultText,
  hasHidden,
  linesOf,
  namesOf,
  pairs,
  recordName,
  recordsPath,
  showDay,
  spoken,
  targetFrom,
  topOf,
} from './fieldwork';
import type { Definition, QuestionText, QuestionType } from './forms';

const ask = (key: string, type: QuestionType, more: object = {}) =>
  ({ key, type, label: { en: `The ${key}` }, ...more }) as QuestionText;
const HOUSE: Definition = {
  languages: ['en'],
  requires_consent: false,
  gps_enabled: false,
  sections: [
    {
      title: { en: 'Home' },
      questions: [
        ask('village', 'short_text'),
        ask('head', 'short_text', { identifier: true }),
        ask('water', 'single_select', {
          options: [
            { value: 'river', label: { en: 'A river' } },
            { value: 'well', label: { en: 'A well' } },
          ],
        }),
        ask('people', 'repeat_group', {
          questions: [
            ask('called', 'short_text', { identifier: true }),
            ask('age', 'integer', { constraints: { min: 0, max: 120 } }),
          ],
        }),
      ],
    },
  ],
};
const SENT = { people: [{ age: 40 }, { age: 7 }], village: 'Mvumi', water: 'well' };
const NAMES = namesOf({
  answers: [
    { question_key: 'head', value: 'Asha Mfano' },
    { question_key: 'called', value: [[1, 'Juma Mfano']] },
  ],
  media: [],
  sent_text: null,
});

test('answers stand in the order of the form, and names stay hidden until they are opened', () => {
  const closed = linesOf(HOUSE, SENT);
  expect(closed.map((one) => [one.label, one.text, one.hidden])).toEqual([
    ['The village', 'Mvumi', false],
    ['The head', '', true],
    ['The water', 'A well', false],
    ['The people', '', false],
  ]);
  expect(closed[3]?.rows?.map((row) => row.map((one) => one.text || one.hidden))).toEqual([
    [true, '40'],
    [true, '7'],
  ]);
  expect(hasHidden(closed)).toBe(true);

  // For the owner's look, also what only a later version of the form marks.
  expect(linesOf(HOUSE, {}, undefined, ['village'])[0]?.hidden).toBe(true);

  const open = linesOf(HOUSE, SENT, NAMES);
  expect(open[1]?.text).toBe('Asha Mfano');
  // The first row has no name, and the second one has.
  expect(open[3]?.rows?.map((row) => row[0]?.text)).toEqual(['', 'Juma Mfano']);
  expect(hasHidden(open)).toBe(false);
});

test('an answer that does not fit its question is shown as it was sent', () => {
  const text = (type: QuestionType, value: unknown) => answerText(ask('q', type), value, 'en');
  expect(text('yes_no', false)).toBe('No');
  expect(text('consent', false)).toBe('Did not agree');
  expect(text('integer', 0)).toBe('0');
  expect(text('integer', 'many')).toBe('many');
  expect(text('date', '2026-02-31')).toBe('2026-02-31');
  expect(text('date', '2026-12-05')).toBe('5 Dec 2026');
  expect(text('single_select', 'lake')).toBe('lake');
  expect(text('location', { lat: -6.17, lon: 35.74, within: 12 })).toBe(
    '-6.17, 35.74, within 12 metres',
  );
  expect(text('location', { lat: 'x' })).toBe('{"lat":"x"}');
  expect(text('image', 'a'.repeat(64))).toBe('A photo, under “Photos, sound and files”');
  expect(text('image', 'none')).toBe('none');
  const broken = linesOf(HOUSE, { people: ['odd', { age: 3 }] });
  expect(broken[3]?.rows?.[0]?.[0]?.text).toBe('"odd"');
  expect(linesOf(HOUSE, { people: 'odd' })[3]?.text).toBe('odd');
});

test('two copies are compared by what was sent, not by how it is written', () => {
  const found = (left: object, right: object, names = false) =>
    pairs(
      linesOf(HOUSE, { ...left }, names ? NAMES : undefined),
      linesOf(
        HOUSE,
        { ...right },
        names ? namesOf({ answers: [], media: [], sent_text: null }) : undefined,
      ),
    )
      .filter((one) => one.differs)
      .map((one) => one.key);
  expect(found(SENT, SENT)).toEqual([]);
  expect(found(SENT, { ...SENT, people: [{ age: 40 }, { age: 8 }] })).toEqual(['people']);
  expect(found({ ...SENT, village: 7 }, { ...SENT, village: '7' })).toEqual(['village']);
  expect(found(SENT, SENT, true)).toEqual(['head', 'people']);

  const [first] = HOUSE.sections;
  const longer = {
    ...HOUSE,
    sections: [{ title: {}, questions: [...(first?.questions ?? []), ask('extra', 'integer')] }],
  };
  const all = pairs(linesOf(HOUSE, SENT), linesOf(longer, { ...SENT, extra: 1 }));
  expect(all.at(-1)).toMatchObject({ key: 'extra', left: undefined, differs: true });
});

test('every code of the server has plain words, also those about the whole record', () => {
  const says = (key: string, what: string, row?: number) => faultText({ key, what, row }, HOUSE);
  expect(says('age', 'max', 1)).toEqual({
    about: 'The age (number 2)',
    says: 'This is higher or later than the form allows. The form allows: 0 to 120.',
  });
  expect(says('village', 'required').says).toBe('An answer is required, and there is none.');
  expect(says('', 'too_big').about).toBe('The whole record');
  for (const what of 'consent unknown letter left_out time too_big more type'.split(' '))
    expect(says('', what).says).not.toContain(`(${what})`);
  for (const what of 'required type min max future too_short too_long format choice too_few too_many letter'.split(
    ' ',
  ))
    expect(says('village', what).says).not.toContain(`(${what})`);
  expect(says('', 'new_code').says).toContain('(new_code)');
});

test('small things', () => {
  expect(spoken('A7-XK2')).toEqual(['Alfa', 'seven', 'X-ray', 'Kilo', 'two']);
  expect([0, 1, 3, 5, 7, 11, 300].map(topOf)).toEqual([2, 2, 4, 6, 10, 20, 400]);
  expect(['', '200', '1,000', '1 000'].map(targetFrom)).toEqual([undefined, 200, 1000, 1000]);
  for (const wrong of ['0', '7,5', '-3', 'ten', '1000001']) expect(targetFrom(wrong)).toBeNaN();
  expect(showDay('2026-12-31')).toBe('31 Dec 2026');
  expect(recordName({ id: '0193f1c2-0000-7000-8000-0000000abcde', record_number: null })).toBe(
    'Record 0ABCDE',
  );
  expect(recordsPath('p', { form: 'f', state: undefined })).toBe(
    '/projects/p/fieldwork/records?form=f',
  );
});

test('the counts of every operator are added up for each form', () => {
  const line = (instrument_id: string, received: number, day: string) => ({
    ...{ instrument_id, received, operator_id: 'o', refused_consent: 1, waiting: 2, set_aside: 0 },
    last_received_at: `2026-12-${day}T08:00:00Z`,
  });
  const [house, file] = byForm([
    line('house', 3, '30'),
    line('file', 1, '01'),
    line('house', 4, '02'),
  ]);
  expect(house).toMatchObject({ received: 7, refused_consent: 2, waiting: 4 });
  expect(house?.last_received_at).toBe('2026-12-30T08:00:00Z');
  expect(file?.received).toBe(1);
});
