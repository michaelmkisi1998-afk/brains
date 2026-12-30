import { api, ask } from './api';
import type { components } from './api-types';
import { numberFrom } from './plans';
import { words } from './words';

type S = components['schemas'];
export type Rules = S['RulesShown'];
export type Rule = S['RuleShown'];
export type RuleKind = Rules['kind'];
export type Mark = { part: string; marks: number };

const w = words.rules;
const RULES = '/api/v1/projects/{project_id}/rules';

/** The rules on screen, in the order of a thesis: the page first, then what is written on it. */
export const GROUPS = {
  format: [
    ...['paper_width_cm', 'paper_height_cm', 'margin_left_cm', 'margin_right_cm'],
    ...['margin_top_cm', 'margin_bottom_cm', 'font', 'font_size_pt', 'line_spacing', 'justify'],
    ...['front_page_numbers', 'body_page_numbers'],
  ],
  length: ['most_pages', 'least_pages', 'most_words', 'abstract_words'],
  structure: ['chapter_layout', 'citation_style', 'language'],
  similarity: ['similarity_limit_percent'],
  viva: ['viva_required', 'manuscript'],
  marks: ['mark_sheet'],
} as const;

export const nameOf = (key: string) => w.names[key] ?? key;

export function unitOf(key: string): string {
  if (key.endsWith('_cm')) return w.units.cm;
  if (key.endsWith('_pt')) return w.units.pt;
  if (key.endsWith('_pages')) return w.units.pages[1];
  if (key.endsWith('_words')) return w.units.words[1];
  return key.endsWith('_percent') ? w.units.percent : '';
}

/** Two places only where they matter: 4.0 and 2.54. */
const cm = (n: number) => (Math.abs(n * 10 - Math.round(n * 10)) < 1e-9 ? n.toFixed(1) : `${n}`);

/** "4.0 cm", "British English", "20%". */
export function showValue(key: string, value: unknown): string {
  if (value === null || value === undefined) return w.unset;
  if (key === 'mark_sheet' && Array.isArray(value)) return w.marks(value.length);
  const choice = w.choices[key]?.[String(value)];
  if (choice) return choice;
  if (typeof value !== 'number') return String(value);
  const unit = unitOf(key);
  if (unit === w.units.percent) return `${value}%`;
  const number = unit === w.units.cm ? cm(value) : value.toLocaleString('en-GB');
  const [one, many] = [w.units.pages, w.units.words].find((pair) => pair[1] === unit) ?? [
    unit,
    unit,
  ];
  return unit ? `${number} ${value === 1 ? one : many}` : number;
}

/** What was typed or chosen for a rule. Nothing if it is no value yet. */
export function readValue(key: string, text: string, marks: Mark[]): unknown {
  if (key === 'mark_sheet') {
    const whole = marks.every((m) => m.part.trim() && Number.isInteger(m.marks) && m.marks > 0);
    return whole ? marks.map((m) => ({ ...m, part: m.part.trim() })) : undefined;
  }
  if (w.choices[key]) return text === 'true' ? true : text === 'false' ? false : text || undefined;
  const number = numberFrom(text);
  return Number.isFinite(number) ? number : undefined;
}

const same = (a: unknown, b: unknown) => JSON.stringify(a) === JSON.stringify(b);

export type Change = { key: string; from: unknown; to: unknown };

/** What differs between two sets of rules, also where one has no such rule. */
export function changes(before: Rule[], after: Rule[]): Change[] {
  const old = new Map(before.map((rule) => [rule.key, rule.value]));
  const now = new Map(after.map((rule) => [rule.key, rule.value]));
  return [...new Set([...old.keys(), ...now.keys()])]
    .map((key) => ({ key, from: old.get(key), to: now.get(key) }))
    .filter(({ from, to }) => !same(from, to));
}

/** The school's rules that differ from the common ones, also under a rule of the researcher. */
export function schoolChanges(rules: Rule[]): Change[] {
  return rules.flatMap((rule) => {
    const theirs = rule.source === 'own' ? rule.replaces : rule;
    if (theirs?.source !== 'school') return [];
    const from = theirs.replaces?.value;
    return same(from, theirs.value) ? [] : [{ key: rule.key, from, to: theirs.value }];
  });
}

/** True if the school's documents gave none of the page rules. */
export const noPageRules = (rules: Rule[]) =>
  !rules.some((rule) => rule.category === 'format' && (theirs(rule) ?? rule).source === 'school');
const theirs = (rule: Rule) => (rule.source === 'own' ? rule.replaces : undefined);

/** True if the school's documents gave this rule, also under a rule of the researcher. */
export const schoolStates = (rules: Rule[], key: string) =>
  rules.some((rule) => rule.key === key && (theirs(rule) ?? rule).source === 'school');

/** Which address belongs to a rule. Only web addresses are ever made into a link. */
export const linkOf = (rule: Rule) =>
  /^https?:\/\//.test(rule.source_url ?? '') ? (rule.source_url as string) : undefined;

export function rulesApi(project: string, kind: RuleKind) {
  const path = { project_id: project };
  const query = { kind };
  return {
    show: () => ask(api.GET(RULES, { params: { path, query } })),
    choose: (school: string | null) =>
      ask(api.PUT(`${RULES}/school`, { params: { path, query }, body: { school_id: school } })),
    setLevel: (level: Rules['level']) =>
      ask(api.PUT(`${RULES}/level`, { params: { path, query }, body: { level } })),
    accept: () => ask(api.POST(`${RULES}/accept-newer`, { params: { path, query } })),
    setOwn: (key: string, body: S['NewOwnRule']) =>
      ask(api.PUT(`${RULES}/own/{key}`, { params: { path: { ...path, key }, query }, body })),
    removeOwn: (key: string, applies_to: 'all' | RuleKind) =>
      ask(
        api.DELETE(`${RULES}/own/{key}`, {
          params: { path: { ...path, key }, query: { kind, applies_to } },
        }),
      ),
  };
}
export const schools = async () => (await ask(api.GET('/api/v1/schools'))).items;
export const rulesKey = (project: string, kind: RuleKind) =>
  ['projects', project, 'rules', kind] as const;
