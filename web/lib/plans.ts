import { api, ask } from './api';
import type { components } from './api-types';
import { words } from './words';

type S = components['schemas'];
export type Plan = S['PlanShown'];
export type Step = S['StepShown'];
export type Plans = S['Plans'];
export type StepText = S['StepText'];
export type Method = S['MethodShown'];
export type Role = S['StepVariableIn']['role'];
export type Size = S['SampleSizeShown'];
export type Calculation = S['Calculation'];
export type SizeMethod = Calculation['method'];
export type Asked = S['SampleSizeAsked']['ask'];

const PLANS = '/api/v1/projects/{project_id}/analysis-plans';
const ONE = `${PLANS}/{plan_id}` as const;
const STEP = `${ONE}/steps/{step_id}` as const;
const METHODS = '/api/v1/projects/{project_id}/analysis-methods';
const SIZE = '/api/v1/projects/{project_id}/sample-size';

export const plansKey = (project: string) => ['projects', project, 'plans'] as const;
export const sizesKey = (project: string) => ['projects', project, 'sizes'] as const;

export function plansApi(project: string) {
  const path = { project_id: project };
  const at = (plan: string) => ({ path: { ...path, plan_id: plan } });
  const of = (plan: string, step: string) => ({ path: { ...path, plan_id: plan, step_id: step } });
  const match = (version: number) => ({ header: { 'If-Match': version } });
  const once = (key: string) => ({ header: { 'Idempotency-Key': key } });
  return {
    methods: () => ask(api.GET(METHODS, { params: { path } })),
    suggest: (body: S['Question']) =>
      ask(api.POST(`${METHODS}/suggest`, { params: { path }, body })),
    every: () => ask(api.GET(PLANS, { params: { path } })),
    show: (plan: string) => ask(api.GET(ONE, { params: at(plan) })),
    make: (key: string) => ask(api.POST(PLANS, { params: { path, ...once(key) } })),
    write: (plan: string, body: S['PlanText'], version: number) =>
      ask(api.PUT(ONE, { params: { ...at(plan), ...match(version) }, body })),
    addStep: (plan: string, body: StepText, key: string) =>
      ask(api.POST(`${ONE}/steps`, { params: { ...at(plan), ...once(key) }, body })),
    changeStep: (plan: string, step: string, body: StepText, version: number) =>
      ask(api.PUT(STEP, { params: { ...of(plan, step), ...match(version) }, body })),
    removeStep: (plan: string, step: string) => ask(api.DELETE(STEP, { params: of(plan, step) })),
    lock: (plan: string, body: S['Lock'], version: number) =>
      ask(api.POST(`${ONE}/lock`, { params: { ...at(plan), ...match(version) }, body })),
    sizes: () => ask(api.GET(SIZE, { params: { path } })),
    calculate: (asked: Asked) =>
      ask(api.POST(`${SIZE}/calculate`, { params: { path }, body: { ask: asked } })),
    keepSize: (body: S['SampleSizeKept'], key: string) =>
      ask(api.POST(SIZE, { params: { path, ...once(key) }, body })),
  };
}
export type PlansApi = ReturnType<typeof plansApi>;

/** The locked plan that stands now. A new version needs a reason only if there is one. */
export const standing = ({ plans }: Plans) =>
  plans.find((one) => one.status === 'locked' && !one.replaced);

/** "2,5" and "2.5" are the same, and "10,000" is ten thousand. Nothing typed is not a number. */
export function numberFrom(typed: string): number {
  const text = typed.trim().replace(/%$/, '').trim();
  if (!text) return Number.NaN;
  const thousands = /^[-+]?[1-9]\d{0,2}(,\d{3})+(\.\d+)?$/.test(text);
  return Number(thousands ? text.replaceAll(',', '') : text.replace(',', '.'));
}

// Sample size: what each method asks

type Kind = 'percent' | 'number' | 'whole';
export type SizeField = {
  /** Its name in the question to the server. */
  name: string;
  /** Its name in the words, where one name is asked in several ways. */
  say: string;
  kind: Kind;
  first?: string;
  optional?: boolean;
};
const field = (name: string, kind: Kind, more: Partial<SizeField> = {}): SizeField => ({
  name,
  say: name,
  kind,
  ...more,
});
const CONFIDENCE = field('confidence', 'percent', { first: '95' });
const POWER = field('power', 'percent', { first: '80' });
const ratio = (say = 'ratio') => field('ratio', 'number', { say, first: '1' });

export const SIZE_FIELDS: Record<SizeMethod, SizeField[]> = {
  one_proportion: [
    field('expected', 'percent'),
    field('margin', 'percent', { say: 'margin_share', first: '5' }),
    CONFIDENCE,
  ],
  one_mean: [field('deviation', 'number'), field('margin', 'number'), CONFIDENCE],
  two_proportions: [
    field('first', 'percent'),
    field('second', 'percent'),
    ratio(),
    CONFIDENCE,
    POWER,
  ],
  two_means: [
    field('difference', 'number'),
    field('first_deviation', 'number'),
    field('second_deviation', 'number'),
    ratio(),
    CONFIDENCE,
    POWER,
  ],
  case_control: [
    field('exposed_controls', 'percent'),
    field('odds_ratio', 'number'),
    ratio('ratio_case_control'),
    CONFIDENCE,
    POWER,
  ],
  cohort: [
    field('risk_unexposed', 'percent'),
    field('risk_ratio', 'number'),
    ratio('ratio_cohort'),
    CONFIDENCE,
    POWER,
  ],
  survival: [
    field('hazard_ratio', 'number'),
    field('event_part', 'percent'),
    ratio(),
    CONFIDENCE,
    POWER,
  ],
};
const MORE = [
  field('non_response', 'percent', { optional: true }),
  field('cluster_size', 'whole', { optional: true }),
  field('cluster_likeness', 'number', { optional: true }),
  field('design_effect', 'number', { optional: true }),
];
/** Only one population can be small. When groups are compared, the correction makes no sense. */
export const moreFields = (method: SizeMethod): SizeField[] =>
  method === 'one_proportion' || method === 'one_mean'
    ? [...MORE, field('population', 'whole', { optional: true })]
    : MORE;

export const firstAnswers = (method: SizeMethod): Record<string, string> =>
  Object.fromEntries(SIZE_FIELDS[method].map(({ name, first = '' }) => [name, first]));

/** What was typed, as the server wants it, and the fields that hold no number. */
export function sizeAsked(
  method: SizeMethod,
  typed: Record<string, string>,
): { ask: Asked; wrong: string[] } {
  const wrong: string[] = [];
  const out: Record<string, unknown> = { method };
  for (const { name, kind, optional } of [...SIZE_FIELDS[method], ...moreFields(method)]) {
    const text = typed[name] ?? '';
    if (optional && !text.trim()) continue;
    const n = numberFrom(text);
    if (!Number.isFinite(n) || (kind === 'whole' && !Number.isInteger(n))) wrong.push(name);
    // 7 percent is 0.07, and not 0.07000000000000001.
    else out[name] = kind === 'percent' ? Number((n / 100).toPrecision(12)) : n;
  }
  return { ask: out as Asked, wrong };
}

const plain = new Intl.NumberFormat('en-GB', { maximumFractionDigits: 6 });
export const showNumber = (n: number) => plain.format(n);

export const statusOf = ({ status, replaced }: { status: string; replaced: boolean }) =>
  words.plan.status[replaced ? 'replaced' : status === 'locked' ? 'locked' : 'draft'];
