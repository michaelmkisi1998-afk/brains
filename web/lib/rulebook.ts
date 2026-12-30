import { api, ask } from './api';
import type { components } from './api-types';
import { HQ } from './hq';
import { GROUPS, nameOf } from './rules';
import { words } from './words';

type S = components['schemas'];
export type Book = S['RuleBook'];
export type Written = S['WrittenRule'];
export type RuleChange = S['RuleChange'];

const w = words.rulebook;
const ONE = '/api/v1/hq/rules/{whose}';

export const booksKey = [...HQ, 'rules'] as const;
export const bookKey = (whose: string) => [...booksKey, whose] as const;

export const everyBook = () => ask(api.GET('/api/v1/hq/rules'));
export const addSchool = (body: S['NewSchool']) => ask(api.POST('/api/v1/hq/schools', { body }));

export function bookApi(whose: string) {
  const path = { whose };
  return {
    show: () => ask(api.GET(ONE, { params: { path } })),
    version: (id: string) =>
      ask(
        api.GET('/api/v1/hq/rule-versions/{version_id}', { params: { path: { version_id: id } } }),
      ),
    save: (rules: Written[], replaces: string | null) =>
      ask(api.PUT(`${ONE}/draft`, { params: { path }, body: { rules, replaces } })),
    drop: (draft: string) =>
      ask(
        api.DELETE(`${ONE}/draft/{draft_id}`, { params: { path: { ...path, draft_id: draft } } }),
      ),
    publish: (draft_id: string, code: string) =>
      ask(api.POST(`${ONE}/publish`, { params: { path }, body: { draft_id, code } })),
  };
}

/** Every rule that BRAINS understands, by its name on screen. */
export const RULES: Record<string, string> = Object.fromEntries(
  Object.values(GROUPS)
    .flat()
    .map((key) => [key, nameOf(key)]),
);

export const placeOf = (rule: { key: string; applies_to: string }) =>
  `${rule.key}/${rule.applies_to}`;

/** "Left margin · Master’s" */
export const titleOf = ({ key, applies_to }: { key: string; applies_to: string }) =>
  `${nameOf(key)} · ${w.applies[applies_to as Written['applies_to']] ?? applies_to}`;

/** The server names a rule by its key. People read its name. */
export const faultIn = (fault: string) =>
  fault.replace(/^(\w+) \((\w+)\)/, (_, key: string, applies_to: string) =>
    titleOf({ key, applies_to }),
  );

/** The rules with this one in the place of the old one, or at the end if it is new. */
export function withRule(rules: Written[], rule: Written, old?: Written): Written[] {
  if (!old) return [...rules, rule];
  return rules.map((one) => (placeOf(one) === placeOf(old) ? rule : one));
}
