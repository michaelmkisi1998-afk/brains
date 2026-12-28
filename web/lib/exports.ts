import { api, ask } from './api';
import type { components } from './api-types';
import { type Rule, showValue, unitOf } from './rules';
import { words } from './words';

type S = components['schemas'];
export type Export = S['ExportShown'];
export type Check = S['Check'];

const w = words.exports;
const EXPORTS = '/api/v1/projects/{project_id}/documents/{document_id}/exports';
const ONE = '/api/v1/projects/{project_id}/exports/{export_id}';

export const startExport = (project: string, document: string) =>
  ask(api.POST(EXPORTS, { params: { path: { project_id: project, document_id: document } } }));
export const everyExport = async (project: string, document: string) =>
  (
    await ask(
      api.GET(EXPORTS, { params: { path: { project_id: project, document_id: document } } }),
    )
  ).items;
export const oneExport = (project: string, id: string) =>
  ask(api.GET(ONE, { params: { path: { project_id: project, export_id: id } } }));

/** A new link each time, because one works for 5 minutes only. The file is saved, never shown. */
export async function downloadExport(project: string, id: string, type: 'docx' | 'pdf') {
  const path = { project_id: project, export_id: id, type };
  window.location.assign((await ask(api.GET(`${ONE}/{type}`, { params: { path } }))).url);
}

export const exportsKey = (project: string, document: string) =>
  ['projects', project, 'exports', document] as const;
export const exportsPath = (project: string, document?: string) =>
  `/projects/${project}/exports${document ? `?document=${document}` : ''}`;

// What a check says, in plain words

/** "3", "3 and 4", "3, 4 and 7". */
const list = (items: (string | number)[]) =>
  items.length < 2 ? items.join('') : `${items.slice(0, -1).join(', ')} ${w.and} ${items.at(-1)}`;

const MOST_NAMED = 10; // The server names no more pages than this.
function pagesOf(pages: number[]): string {
  const [first] = pages;
  if (first === undefined) return '';
  if (pages.length === 1) return w.onPages(w.onePage(first));
  const all = w.somePages(list(pages));
  return w.onPages(pages.length < MOST_NAMED ? all : `${all} ${w.more}`);
}

const size = (value: unknown) =>
  Array.isArray(value) ? value.map((n) => showValue('paper_width_cm', n)).join(' × ') : '';
/** A letter that cannot be drawn may be unseen here too, so its number is added. */
const letter = (one: string) =>
  `“${one}” (U+${(one.codePointAt(0) ?? 0).toString(16).toUpperCase().padStart(4, '0')})`;

function wrong({ rule, wanted, found }: Check): { says: string; fix: string } {
  const want = showValue(rule, wanted);
  const got = showValue(rule, found);
  switch (rule) {
    case 'paper':
      return { says: w.found(size(wanted), size(found)), fix: w.fix.paper };
    case 'margin_bottom_cm':
      return { says: w.below(want), fix: w.fix.margin_bottom_cm };
    case 'page_numbers':
      return { says: w.numbersWrong, fix: w.fix.page_numbers };
    case 'font': {
      const all = Array.isArray(found) ? found.map(String) : [String(found)];
      // One list holds the names of fonts and the letters that are missing.
      const letters = all.filter((one) => [...one].length === 1);
      const fonts = all.filter((one) => [...one].length > 1);
      const says = [
        letters.length ? w.letters(want, list(letters.map(letter))) : '',
        fonts.length ? w.otherFonts(want, list(fonts)) : '',
      ];
      return { says: says.filter(Boolean).join('; '), fix: w.fix.font };
    }
    case 'font_size_pt': {
      const sizes = (Array.isArray(found) ? found : [found]).map((n) => showValue(rule, n));
      return { says: w.found(want, list(sizes)), fix: w.fix.ours };
    }
    case 'justify':
      return { says: w.uneven, fix: w.fix.ours };
    case 'most_pages':
      return { says: w.most(want, got), fix: w.fix.most };
    case 'most_words':
    case 'abstract_words':
      return { says: w.most(want, got), fix: w.fix.mostWords };
    case 'least_pages':
      return { says: w.least(want, got), fix: w.fix.least };
  }
  const margin = unitOf(rule) === words.rules.units.cm;
  return { says: w.found(want, got), fix: margin ? w.fix.margin : w.fix.ours };
}

/** Who asks for it. An older export may have been made by other rules, and then nobody is named. */
function asker(check: Check, rules: Rule[], school: string): string {
  const key = check.rule === 'paper' ? 'paper_width_cm' : check.rule;
  const wanted = check.rule === 'paper' ? (check.wanted as number[])[0] : check.wanted;
  const rule = rules.find((one) => one.key === key);
  if (!rule || rule.value !== wanted) return '';
  return rule.source === 'school' ? w.as.school(school) : w.as[rule.source];
}

export type Said = { ok: boolean; name: string; says: string; pages: string; fix: string };

/** One check as a sentence. A broken one also says where, and what to do. */
export function say(check: Check, rules: Rule[], school = ''): Said {
  const { rule, ok, wanted } = check;
  const name = w.names[rule] ?? words.rules.names[rule] ?? rule;
  if (!ok) return { ok, name, ...wrong(check), pages: pagesOf(check.pages) };
  const value =
    rule === 'page_numbers' ? w.right : rule === 'paper' ? size(wanted) : showValue(rule, wanted);
  return { ok, name, says: `${value}${asker(check, rules, school)}`, pages: '', fix: '' };
}
