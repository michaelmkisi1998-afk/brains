import { api, ask } from './api';
import type { components } from './api-types';
import { words } from './words';

type S = components['schemas'];
export type Mission = S['MissionShown'];
export type Service = S['Service'];

const PLACE = '/api/v1/projects/{project_id}/documents/{document_id}/mission';
const at = (project: string, document: string) => ({
  params: { path: { project_id: project, document_id: document } },
});

export const missionKey = (project: string, document: string) =>
  ['projects', project, 'mission', document] as const;
export const showMission = (project: string, document: string) =>
  ask(api.GET(PLACE, at(project, document)));
export const finishMission = (project: string, document: string) =>
  ask(api.POST(PLACE, at(project, document)));

export const serviceKey = ['service'] as const;
export const myService = () => ask(api.GET('/api/v1/me/service'));

/** The mission name for a kind of document. Some kinds have only a plain name. */
export const missionName = (kind: string): string | undefined =>
  (words.missions.names as Record<string, string>)[kind];
export const rankName = (rank: string): string =>
  (words.missions.ranks as Record<string, string>)[rank] ?? rank;
