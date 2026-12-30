import { api, ask } from './api';
import type { components } from './api-types';
import { type Cite, slim, type Text } from './blocks';
import type { Section } from './saver';

type S = components['schemas'];
export type DocumentShown = S['DocumentShown'];
export type Line = S['SectionLine'];
export type Version = S['VersionShown'];
export type Kind = S['NewDocument']['kind'];

const DOCUMENTS = '/api/v1/projects/{project_id}/documents';
const ONE = `${DOCUMENTS}/{document_id}` as const;
const SECTION = `${ONE}/sections/{section_id}` as const;

/** Every call about one document. */
export function documentApi(project: string, document: string) {
  const path = { project_id: project, document_id: document };
  const at = (section: string) => ({ path: { ...path, section_id: section } });
  const over = (section: string, version: number) => ({
    ...at(section),
    header: { 'If-Match': version },
  });
  return {
    show: () => ask(api.GET(ONE, { params: { path } })),
    confirm: () => ask(api.POST(`${ONE}/confirm`, { params: { path } })),
    read: (section: string): Promise<Section> =>
      ask(api.GET(SECTION, { params: at(section), cache: 'no-store' })),
    write: (section: string, text: Text, version: number, leaving = false): Promise<Section> => {
      // Without what the API fills in, so that large tables stay under its limit.
      const body = { ...text, blocks: slim(text.blocks) } as Text;
      // A browser finishes a small request even after the page is closed.
      const keepalive = leaving && JSON.stringify(body).length < 15_000;
      return ask(api.PUT(SECTION, { params: over(section, version), body, keepalive }));
    },
    /** How these citations look in the style of the university. Nothing is saved. */
    look: async (section: string, cites: Cite[]) =>
      (await ask(api.POST(`${SECTION}/citations`, { params: at(section), body: { cites } }))).cites,
    add: (heading: string, level: number, after: string | null, key: string) =>
      ask(
        api.POST(`${ONE}/sections`, {
          params: { path, header: { 'Idempotency-Key': key } },
          body: { heading, level, after },
        }),
      ),
    change: (body: S['DocumentChanges']) => ask(api.PATCH(ONE, { params: { path }, body })),
    remove: (section: string, version: number) =>
      ask(api.DELETE(SECTION, { params: over(section, version) })),
    move: (section: string, version: number, after: string | null) =>
      ask(api.POST(`${SECTION}/move`, { params: over(section, version), body: { after } })),
    looksRight: (section: string, version: number) =>
      ask(api.POST(`${SECTION}/looks-right`, { params: over(section, version) })),
    split: (section: string, version: number, where: number, level: number) =>
      ask(
        api.POST(`${SECTION}/split`, {
          params: over(section, version),
          body: { at: where, level },
        }),
      ),
    join: (section: string, version: number) =>
      ask(api.POST(`${SECTION}/join`, { params: over(section, version) })),
    versions: async () => (await ask(api.GET(`${ONE}/versions`, { params: { path } }))).items,
    version: (id: string) =>
      ask(
        api.GET(`${ONE}/versions/{version_id}`, { params: { path: { ...path, version_id: id } } }),
      ),
    saveVersion: (label: string | null) =>
      ask(api.POST(`${ONE}/versions`, { params: { path }, body: { label } })),
    bringBack: (id: string) =>
      ask(
        api.POST(`${ONE}/versions/{version_id}/bring-back`, {
          params: { path: { ...path, version_id: id } },
        }),
      ),
  };
}
export type DocumentApi = ReturnType<typeof documentApi>;

export const everyDocument = async (project: string) =>
  (await ask(api.GET(DOCUMENTS, { params: { path: { project_id: project } } }))).items;

/** `key` makes an empty document safe to ask for twice. An uploaded file is safe already. */
export const makeDocument = (
  project: string,
  kind: Kind,
  title: string,
  file: string | null,
  key?: string,
) =>
  ask(
    api.POST(DOCUMENTS, {
      params: { path: { project_id: project }, header: { 'Idempotency-Key': key } },
      body: { kind, title, file_id: file },
    }),
  );

/** A new link each time, because one works for 5 minutes only. The file is saved, never shown. */
export async function downloadFile(project: string, file: string) {
  const { url } = await ask(
    api.GET('/api/v1/projects/{project_id}/files/{file_id}/download', {
      params: { path: { project_id: project, file_id: file } },
    }),
  );
  window.location.assign(url);
}

export const documentKey = (project: string, document: string) =>
  ['projects', project, 'documents', document] as const;
export const checkPath = (project: string, document: string) =>
  `/projects/${project}/chapters/${document}/check`;
export const editorPath = (project: string, document: string) =>
  `/projects/${project}/chapters/${document}`;
