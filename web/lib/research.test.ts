import { expect, test } from 'vitest';
import { inOrder, lanesOf, namesOf, type Part, type Study, short } from './research';

const part = (id: string, kind: Part['kind'], details: Part['details'] = {}, position = 1) =>
  ({ id, kind, content: id, label: null, details, position }) as Part;
const link = (from: string, to: string, relation = 'answers') =>
  ({ id: null, from_id: from, to_id: to, relation, status: 'confirmed' }) as Study['links'][number];

const study: Study = {
  components: [
    part('q', 'question'),
    part('o2', 'objective', { scope: 'specific' }, 3),
    part('o1', 'objective', { scope: 'specific' }, 2),
    part('g', 'objective', { scope: 'general' }, 1),
    part('v', 'variable', { name: 'Distance' }),
    part('t', 'title'),
  ],
  links: [link('q', 'o1'), link('v', 'q', 'measures'), link('o1', 'g', 'supports')],
  gaps: [
    { component_id: 'o1', kind: 'objective_without_analysis' },
    { component_id: 'o2', kind: 'objective_without_question' },
  ],
  out_of_date: [],
};

test('parts are named by their kind, and numbered only if there are more', () => {
  const names = namesOf(inOrder(study.components));
  expect(names.get('g')).toBe('General objective');
  expect(names.get('o2')).toBe('Specific objective 2');
  expect(names.get('v')).toBe('Variable: Distance');
  expect(names.get('t')).toBe('Title');
});

test('each objective has its own way, with a stop for what is missing', () => {
  const { lanes, apart } = lanesOf(study);
  const stops = lanes.map((lane) => [
    lane.objective.id,
    ...lane.stations.map((one) => `${one.kind}:${one.parts.map((p) => p.id)}`),
  ]);
  expect(stops).toEqual([
    ['g'],
    ['o1', 'question:q', 'variable:v', 'analysis_note:'],
    ['o2', 'question:'],
  ]);
  expect(apart.map((one) => one.id)).toEqual(['t']);
});

test('two parts that do not agree are joined by a broken line, and a circle ends', () => {
  const odd = { ...study, links: [...study.links, link('q', 'v', 'contradicts')] };
  const way = lanesOf(odd).lanes[1];
  expect(way?.stations.map((one) => one.linked)).toEqual([false, false, false]);
});

test('a long text is cut between two words', () => {
  expect(short('one two three', 9)).toBe('one two…');
  expect(short('one', 9)).toBe('one');
});
