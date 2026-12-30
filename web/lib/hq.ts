import type { components } from './api-types';
import { words } from './words';

type S = components['schemas'];
export type PersonLine = S['PersonLine'];
export type Person = S['PersonShown'];
export type Action = S['ActionShown'];
export type Switches = S['Switches'];
export type Tip = S['TipShown'];
export type Announcement = S['AnnouncementShown'];
export type Request = S['RequestShown'];
export type Engine = S['Engine'];
export type Job = S['JobShown'];
export type AiUse = S['AiUse'];
export type Login = S['LoginRecord'];

const w = words.hq;

/** Changes in HQ show in several of its lists, so all of them are asked for again. */
export const HQ = ['hq'] as const;

const dollars = new Intl.NumberFormat('en-US', { style: 'currency', currency: 'USD' });
export const showMoney = (usd: number) => dollars.format(usd);

/** "50", "2.5", "2,5" and "1,000" are all how people type it. */
export function dollarsFrom(typed: string): number {
  const text = typed.trim().replace(/^\$\s*/, '');
  if (!text) return Number.NaN;
  return Number(
    /^\d{1,3}(,\d{3})+(\.\d+)?$/.test(text) ? text.replaceAll(',', '') : text.replace(',', '.'),
  );
}

/** "3.4 MB", in steps of 1024. */
export function showSize(bytes: number): string {
  const units = ['bytes', 'KB', 'MB', 'GB', 'TB'];
  let [n, at] = [bytes, 0];
  while (n >= 1024 && at < units.length - 1) [n, at] = [n / 1024, at + 1];
  return `${at ? n.toFixed(1) : n} ${units[at]}`;
}

const STATES: Record<string, Record<string, string>> = {
  'hq.switch.new_accounts': w.switches.new_accounts.states,
  'hq.switch.world': w.switches.world.states,
  'hq.switch.imports': { true: w.switches.on, false: w.switches.off },
  'hq.switch.ai': { true: w.switches.on, false: w.switches.off },
  'hq.switch.exports': { true: w.switches.on, false: w.switches.off },
};
const STATUSES = { ...w.support.filters, ...w.engine.statuses, ...w.people.statuses };

/** An old or new value from the Logbook, in words. */
export function showDetail(action: string, value: unknown): string {
  if (value === null || value === undefined || value === '') return w.logbook.nothing;
  if (typeof value === 'object') {
    const tip = value as Partial<Tip>;
    if (tip.text_en === undefined) return JSON.stringify(value);
    const more = [`${w.tips.place} ${tip.position}`, tip.is_on ? w.tips.on : w.tips.off];
    return [tip.text_en, tip.text_sw, ...more].filter(Boolean).join(' · ');
  }
  if (action.startsWith('hq.ai_limit.')) return showMoney(Number(value));
  const text = String(value);
  const known = STATES[action]?.[text];
  if (known) return known;
  if (typeof value === 'boolean') return value ? w.logbook.yes : w.logbook.no;
  // What an admin typed is shown as it is, even if it is the same as one of our own words.
  const typed = action === 'hq.announced' || action === 'hq.switch.maintenance';
  return (typed ? undefined : STATUSES[text as keyof typeof STATUSES]) ?? text;
}

/** False where the line of the Logbook says it all. */
export const hasDetails = ({ details }: Action) =>
  (details.old ?? null) !== null || (details.new ?? null) !== null;
