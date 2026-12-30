import { api, ask } from './api';
import type { components } from './api-types';
import { words } from './words';

type S = components['schemas'];
export type Study = S['OperationMap'];
export type Part = S['ComponentShown'];
export type PartKind = Part['kind'];
export type Link = Study['links'][number];
export type Gap = S['Gap'];
export type Dated = S['MarkShown'];
export type NewPart = S['NewComponent'];
export type Relation = Link['relation'];

const w = words.research;
const STUDY = '/api/v1/projects/{project_id}/research';
const ONE = `${STUDY}/{part_id}` as const;

export const studyKey = (project: string) => ['projects', project, 'research'] as const;

export function studyApi(project: string) {
  const path = { project_id: project };
  const at = (part: string) => ({ path: { ...path, part_id: part } });
  return {
    show: () => ask(api.GET(STUDY, { params: { path } })),
    add: (body: NewPart, key: string) =>
      ask(api.POST(STUDY, { params: { path, header: { 'Idempotency-Key': key } }, body })),
    affected: (part: string) => ask(api.GET(`${ONE}/affected`, { params: at(part) })),
    change: (part: string, body: S['ComponentText'], version: number) =>
      ask(api.PUT(ONE, { params: { ...at(part), header: { 'If-Match': version } }, body })),
    confirm: (part: string) => ask(api.POST(`${ONE}/confirm`, { params: at(part) })),
    remove: (part: string) => ask(api.DELETE(ONE, { params: at(part) })),
    join: (body: S['NewLink']) => ask(api.POST(`${STUDY}/links`, { params: { path }, body })),
    partWays: (link: string) =>
      ask(api.DELETE(`${STUDY}/links/{link_id}`, { params: { path: { ...path, link_id: link } } })),
    looked: ({ target_kind, target_id }: Dated) =>
      ask(api.POST(`${STUDY}/looked`, { params: { path }, body: { target_kind, target_id } })),
  };
}
export type StudyApi = ReturnType<typeof studyApi>;

// Names and order

export const KINDS = Object.keys(w.kinds) as PartKind[];

const kindName = (part: Part) =>
  part.kind === 'objective'
    ? w.objectives[part.details?.scope === 'general' ? 'general' : 'specific']
    : w.kinds[part.kind];

/** "Specific objective 2", "Variable: Distance", or the kind alone if there is only one. */
export function namesOf(parts: Part[]): Map<string, string> {
  const out = new Map<string, string>();
  for (const part of parts) {
    const kind = kindName(part);
    const own = part.kind === 'variable' ? part.details?.name : part.label;
    const alike = parts.filter((one) => kindName(one) === kind);
    const number = alike.length > 1 ? ` ${alike.indexOf(part) + 1}` : '';
    out.set(part.id, typeof own === 'string' && own ? `${kind}: ${own}` : kind + number);
  }
  return out;
}

export function inOrder(parts: Part[]): Part[] {
  const general = (part: Part) => (part.details?.scope === 'general' ? 0 : 1);
  return [...parts].sort(
    (a, b) =>
      KINDS.indexOf(a.kind) - KINDS.indexOf(b.kind) ||
      general(a) - general(b) ||
      a.position - b.position,
  );
}

export const short = (text: string, most = 180) =>
  text.length <= most ? text : `${text.slice(0, most).replace(/\s+\S*$/, '')}…`;

export const gapsOf = (study: Study, part: string | null) =>
  study.gaps.filter((gap) => gap.component_id === part);
export const isDated = (study: Study, part: string) =>
  study.out_of_date.some((mark) => mark.target_id === part);

// The map

/** One stop on the way from an objective. Without parts, it is a gap. */
export type Station = { kind: PartKind; parts: Part[]; linked: boolean };
export type Lane = { objective: Part; stations: Station[] };

/** The parts that stand on this one, through any number of links, but not through an objective. */
function standOn(study: Study, objective: Part): Part[] {
  const found = new Set([objective.id]);
  const waiting = [objective.id];
  while (waiting.length) {
    const to = waiting.pop();
    for (const link of study.links) {
      const from = study.components.find((one) => one.id === link.from_id);
      if (link.to_id !== to || !from || found.has(from.id) || from.kind === 'objective') continue;
      found.add(from.id);
      waiting.push(from.id);
    }
  }
  return study.components.filter((one) => found.has(one.id) && one.id !== objective.id);
}

const FIRST: PartKind[] = ['question', 'hypothesis', 'variable', 'analysis_note'];

/** A way for each objective, and the parts that no objective leads to. */
export function lanesOf(study: Study): { lanes: Lane[]; apart: Part[] } {
  const parts = inOrder(study.components);
  const lanes = parts
    .filter((one) => one.kind === 'objective')
    .map((objective) => {
      const on = inOrder(standOn(study, objective));
      const gaps = gapsOf(study, objective.id).map((gap) => gap.kind);
      const kinds = [...FIRST, ...KINDS.filter((kind) => !FIRST.includes(kind))];
      const stations = kinds.flatMap((kind): Station[] => {
        const here = on.filter((one) => one.kind === kind);
        const linked = !study.links.some(
          (link) =>
            link.relation === 'contradicts' &&
            here.some((one) => one.id === link.from_id || one.id === link.to_id),
        );
        if (here.length) return [{ kind, parts: here, linked }];
        const missing =
          (kind === 'question' && gaps.includes('objective_without_question')) ||
          (kind === 'analysis_note' && gaps.includes('objective_without_analysis'));
        return missing ? [{ kind, parts: [], linked: false }] : [];
      });
      return { objective, stations };
    });
  const placed = new Set(
    lanes.flatMap((lane) => [
      lane.objective.id,
      ...lane.stations.flatMap((one) => one.parts.map((part) => part.id)),
    ]),
  );
  return { lanes, apart: parts.filter((one) => !placed.has(one.id)) };
}
