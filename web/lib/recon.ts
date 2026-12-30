import { api, ask } from './api';
import type { components } from './api-types';

type S = components['schemas'];
export type Recon = S['Recon'];
export type Issue = S['IssueShown'];
export type Severity = Issue['severity'];
export type Inspection = S['Inspection'];
export type Score = S['ScoreShown'];
export type Loss = S['LossShown'];

const IN = '/api/v1/projects/{project_id}/documents/{document_id}';
const at = (project: string, document: string) => ({
  params: { path: { project_id: project, document_id: document } },
});

export const reconKey = (project: string, document: string) =>
  ['projects', project, 'recon', document] as const;
export const showRecon = (project: string, document: string) =>
  ask(api.GET(`${IN}/recon`, at(project, document)));
export const startRecon = (project: string, document: string) =>
  ask(api.POST(`${IN}/recon`, at(project, document)));

export const settleIssue = (project: string, issue: string, resolved: boolean) => {
  const params = { params: { path: { project_id: project, issue_id: issue } } };
  return ask(
    resolved
      ? api.POST('/api/v1/projects/{project_id}/issues/{issue_id}/resolve', params)
      : api.POST('/api/v1/projects/{project_id}/issues/{issue_id}/reopen', params),
  );
};

export const issuePath = (project: string, document: string, issue: string) =>
  `/projects/${project}/audit?document=${document}&issue=${issue}`;

export const inspectionKey = (project: string, document: string) =>
  ['projects', project, 'inspection', document] as const;
export const showInspection = (project: string, document: string) =>
  ask(api.GET(`${IN}/inspection`, at(project, document)));
export const startInspection = (project: string, document: string) =>
  ask(api.POST(`${IN}/inspection`, at(project, document)));

export const SEVERITIES: Severity[] = ['critical', 'major', 'moderate', 'minor'];

export const isChecking = (recon?: Recon) =>
  recon?.audit?.status === 'queued' || recon?.audit?.status === 'running';
/** Something is still being worked out, so the page asks again. */
export const isMoving = (recon?: Recon) =>
  isChecking(recon) || !!recon?.issues.some((issue) => issue.recheck?.status === 'checking');

export const countOpen = (issues: Issue[]) =>
  SEVERITIES.map(
    (severity) =>
      [
        severity,
        issues.filter((one) => one.status === 'open' && one.severity === severity).length,
      ] as const,
  );
