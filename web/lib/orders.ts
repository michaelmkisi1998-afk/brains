import { api, ask } from './api';
import type { components } from './api-types';

type S = components['schemas'];
export type Comment = S['CommentShown'];
export type CommentText = S['CommentText'];
export type NewComment = S['NewComment'];
export type Response = S['ResponseShown'];

const ORDERS = '/api/v1/projects/{project_id}/orders';
const ONE = `${ORDERS}/{comment_id}` as const;
const RESPONSES = '/api/v1/projects/{project_id}/documents/{document_id}/responses';
const RESPONSE = '/api/v1/projects/{project_id}/responses/{response_id}';

export const ordersKey = (project: string) => ['projects', project, 'orders'] as const;

export function ordersApi(project: string) {
  const path = { project_id: project };
  const at = (comment: string) => ({ path: { ...path, comment_id: comment } });
  return {
    every: async () => (await ask(api.GET(ORDERS, { params: { path } }))).items,
    /** With what was changed for it, which is too much work for a whole list. */
    show: (comment: string) => ask(api.GET(ONE, { params: at(comment) })),
    separate: async (text: string) =>
      (await ask(api.POST(`${ORDERS}/separate`, { params: { path }, body: { text } }))).comments,
    add: async (items: NewComment[], key: string) =>
      (
        await ask(
          api.POST(ORDERS, {
            params: { path, header: { 'Idempotency-Key': key } },
            body: { items },
          }),
        )
      ).items,
    change: (comment: string, body: CommentText, version: number) =>
      ask(api.PUT(ONE, { params: { ...at(comment), header: { 'If-Match': version } }, body })),
    settle: (comment: string, resolved: boolean) =>
      ask(
        resolved
          ? api.POST(`${ONE}/resolve`, { params: at(comment) })
          : api.POST(`${ONE}/reopen`, { params: at(comment) }),
      ),
  };
}

export const responsesKey = (project: string, document: string) =>
  ['projects', project, 'responses', document] as const;
const about = (project: string, document: string) => ({
  params: { path: { project_id: project, document_id: document } },
});
export const everyResponse = async (project: string, document: string) =>
  (await ask(api.GET(RESPONSES, about(project, document)))).items;
export const makeResponse = (project: string, document: string) =>
  ask(api.POST(RESPONSES, about(project, document)));
export const oneResponse = (project: string, id: string) =>
  ask(api.GET(RESPONSE, { params: { path: { project_id: project, response_id: id } } }));

export type Which = 'table' | 'changes';
/** A new link each time, because one works for 5 minutes only. The file is saved, never shown. */
export async function downloadResponse(
  project: string,
  id: string,
  which: Which,
  type: 'docx' | 'pdf',
) {
  const path = { project_id: project, response_id: id, which, type };
  window.location.assign(
    (await ask(api.GET(`${RESPONSE}/{which}/{type}`, { params: { path } }))).url,
  );
}
