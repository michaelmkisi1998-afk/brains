import { expect, test } from 'vitest';
import {
  type Author,
  type Claims,
  detailsOf,
  doiLink,
  lineOf,
  matching,
  needsLook,
  peopleIn,
  type Says,
  type Source,
  toPutRight,
  unseen,
  type Work,
  webLink,
} from './sources';

const person = (given: string, family: string) => ({ given, family, suffix: '' }) as Author;
const source = (id: string, details = {}, more: Partial<Source> = {}) =>
  ({
    id,
    details: detailsOf(details),
    verification: 'verified',
    checking: null,
    retracted: false,
    ...more,
  }) as Source;
const says = (more: Partial<Says> = {}): Says => ({
  reference_id: 'dry',
  title: 'Dry wells',
  ...{ verdict: 'supported', explanation: '', passage: '', page: null, read_from: 'abstract' },
  warning: null,
  ...more,
});
const claims = (...sources: Says[][]): Claims => ({
  claims: sources.map((some, n) => ({
    ...{ section_id: 's', section_name: 'One', cite_id: `c${n}`, claim: 'Wells dry up.' },
    sources: some,
  })),
  checking: false,
  failed: null,
});

test('one line tells which source it is', () => {
  const whole = {
    ...{ year: 2015, venue: 'Nature', volume: '521', issue: '7553', pages: '436-444' },
    authors: [person('Yann', 'LeCun'), person('Yoshua', 'Bengio'), person('G.', 'Hinton')],
  };
  expect(lineOf(detailsOf(whole))).toBe(
    'Yann LeCun, Yoshua Bengio and G. Hinton · 2015 · Nature 521(7553), 436-444',
  );
  expect(lineOf(detailsOf())).toBe('No author given · no year');
  const many = ['A', 'B', 'C', 'D', 'E'].map((name) => person('', name));
  expect(peopleIn(detailsOf({ authors: many }))).toBe('A, B, C and 2 more');
});

test('only what a source is goes to the library, not what the suppliers know besides', () => {
  const work = { ...detailsOf({ title: 'Dry wells' }), abstract: 'Long', records: {} } as Work;
  expect(detailsOf(work)).toEqual(detailsOf({ title: 'Dry wells' }));
});

test('a source is found by any of its words, also without its accents', () => {
  const all = [
    source('a', { title: 'Dry wells in Dodoma', year: 2020 }),
    source('b', { title: 'Eau potable', authors: [person('Zoé', 'Québec')] }),
  ];
  expect(matching(all, ' ')).toHaveLength(2);
  expect(matching(all, 'dodoma 2020').map((one) => one.id)).toEqual(['a']);
  expect(matching(all, 'quebec').map((one) => one.id)).toEqual(['b']);
  expect(matching(all, 'dodoma 2021')).toEqual([]);
});

test('addresses are made into links only if they belong to the web', () => {
  expect(webLink('https://a.example')).toBe('https://a.example');
  expect(webLink('javascript:alert(1)')).toBeUndefined();
  expect(webLink(null)).toBeUndefined();
  expect(doiLink('10.1016/s0140-6736(97)11096-0?x#y')).toBe(
    'https://doi.org/10.1016/s0140-6736(97)11096-0%3Fx%23y',
  );
});

test('a retracted source needs a look although it is real', () => {
  expect(needsLook(source('a'))).toBe(false);
  expect(needsLook(source('a', {}, { retracted: true }))).toBe(true);
  expect(needsLook(source('a', {}, { verification: 'user_provided' }))).toBe(false);
  expect(needsLook(source('a', {}, { verification: 'not_found' }))).toBe(true);
  expect(needsLook(source('a', {}, { verification: 'unverified', checking: 'checking' }))).toBe(
    false,
  );
});

test('a claim waits while any of its sources has a warning, or was retracted', () => {
  const here = new Map([['dry', source('dry')]]);
  const [fine, half] = claims([says()], [says(), says({ warning: 'Only a part.' })]).claims;
  expect(fine && toPutRight(fine, here)).toBe(false);
  expect(half && toPutRight(half, here)).toBe(true);
  const gone = new Map([['dry', source('dry', {}, { retracted: true })]]);
  expect(fine && toPutRight(fine, gone)).toBe(true);
});

test('a sentence is unseen until it was checked, but not because its source was removed', () => {
  const here = new Map([['dry', source('dry')]]);
  const all = claims(
    [says()],
    [says({ verdict: null })],
    [says({ verdict: null, reference_id: 'x' })],
  );
  expect(unseen(all, here)).toBe(1);
});
