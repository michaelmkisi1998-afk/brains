import { api, ask, MEANT, Refusal } from './api';
import { drop, keep, mine, type Upload } from './device-store';
import { type DocumentShown, everyDocument, type Kind, makeDocument } from './documents';
import { sourcesApi } from './sources';
import { words } from './words';

export const MOST_MB = 50;
const MB = 1024 * 1024;
const STALLED = 60_000;

export type Fault = 'oldWord' | 'wrongType' | 'tooLarge' | 'blank';
export type Progress = {
  step: 'sending' | 'checking' | 'reading';
  /** Bytes, while sending. */
  sent: number;
  all: number;
  /** The connection is lost, and it will go on by itself. */
  waiting: boolean;
  /** The project already had these bytes, so nothing was sent. */
  twice: boolean;
};
export type Ending =
  | { document: DocumentShown }
  | { refused: string }
  /** Only part of the file arrived before the page was closed, so it is needed again. */
  | { cut: true };

const typeOf = (name: string) => /\.(docx|pdf)$/i.exec(name)?.[1]?.toLowerCase();
export const titleFrom = (name: string) =>
  name
    .replace(/\.[^.]+$/, '')
    .replaceAll('_', ' ')
    .trim();

const isPdf = (file: { name: string }) => typeOf(file.name) === 'pdf';

/** The same for the PDF of a source. */
export function pdfFaultIn(file: { name: string; size: number }): Fault | undefined {
  return isPdf(file) ? faultIn(file) : 'wrongType';
}

/** What can be known before sending. The server checks everything again. */
export function faultIn(file: { name: string; size: number }): Fault | undefined {
  if (/\.doc$/i.test(file.name)) return 'oldWord';
  if (!typeOf(file.name)) return 'wrongType';
  if (file.size > MOST_MB * MB) return 'tooLarge';
  return file.size ? undefined : 'blank';
}

/** The browser works this out beside the page, so nothing freezes. */
export async function digest(file: Blob): Promise<string> {
  const hash = await crypto.subtle.digest('SHA-256', await file.arrayBuffer());
  return Array.from(new Uint8Array(hash), (b) => b.toString(16).padStart(2, '0')).join('');
}

const pause = (ms: number, signal: AbortSignal) =>
  new Promise<void>((done, stop) => {
    signal.addEventListener('abort', () => stop(signal.reason), { once: true });
    setTimeout(done, ms);
  });

/** Tries again while the line is down or the server is resting, and never gives up on its own. */
async function through<T>(
  work: () => Promise<T>,
  show: (more: Partial<Progress>) => void,
  signal: AbortSignal,
): Promise<T> {
  for (let tries = 0; ; tries += 1) {
    signal.throwIfAborted();
    try {
      const got = await work();
      show({ waiting: false });
      return got;
    } catch (error) {
      if (!(error instanceof Refusal)) throw error;
      const { status } = error;
      if (MEANT.has(error.type) || (status !== 0 && (status < 500 || tries > 4))) throw error;
      show({ waiting: status === 0 });
      await pause(Math.min(1000 * 2 ** tries, 15_000), signal);
    }
  }
}

/** Sends the bytes to the file store. Only this old way of asking tells how far it is. */
function put(url: string, file: File, sent: (bytes: number) => void, signal: AbortSignal) {
  return new Promise<void>((done, stop) => {
    const ask = new XMLHttpRequest();
    const lost = () => stop(new Refusal('offline', 0, '', '', ''));
    let timer = setTimeout(() => ask.abort(), STALLED);
    const moved = () => {
      clearTimeout(timer);
      timer = setTimeout(() => ask.abort(), STALLED);
    };
    signal.addEventListener('abort', () => ask.abort(), { once: true });
    ask.upload.onprogress = (e) => {
      moved();
      sent(e.loaded);
    };
    ask.onloadend = () => clearTimeout(timer);
    ask.onerror = lost;
    ask.onabort = lost;
    ask.onload = () =>
      ask.status >= 200 && ask.status < 300
        ? done()
        : stop(new Refusal('our_fault', 502, words.errors.title, words.errors.store, ''));
    ask.open('PUT', url);
    ask.send(file);
  });
}

type Plan = { user: string; project: string; title: string; kind: Kind };
type Watch = { show: (more: Partial<Progress>) => void; signal: AbortSignal };

/** Sends the bytes, unless the project has them already. `began` is told its name before that. */
async function send(
  file: File,
  project: string,
  { show, signal }: Watch,
  began: (id: string) => Promise<void> = async () => {},
) {
  const type = typeOf(file.name) as 'docx' | 'pdf';
  show({ step: 'sending', sent: 0, all: file.size, twice: false });
  const body = { name: file.name, type, bytes: file.size, sha256: await digest(file) };
  const params = { path: { project_id: project } };
  const asked = await through(
    async () => {
      const got = await ask(api.POST('/api/v1/projects/{project_id}/files', { params, body }));
      if (!got.upload) return { id: got.file.id, twice: got.file.status !== 'waiting' };
      await began(got.file.id);
      await put(got.upload.url, file, (sent) => show({ sent, waiting: false }), signal);
      return { id: got.file.id, twice: false };
    },
    show,
    signal,
  );
  show({ twice: asked.twice, sent: file.size });
  return asked.id;
}

/** Sends the PDF of a source and waits for the check. It never becomes a document. */
export async function sendPdf(
  file: File,
  project: string,
  watch: Watch,
): Promise<{ id: string } | { refused: string }> {
  const id = await send(file, project, watch);
  const checked = await sweep(project, id, true, watch);
  return checked?.status === 'clean' ? { id } : { refused: checked?.reason ?? '' };
}

/** Sends a file, waits for the check, and starts the reading. */
export async function upload(file: File, plan: Plan, watch: Watch): Promise<Ending> {
  const id = await send(file, plan.project, watch, (began) =>
    remember({ ...record(began, file.name, plan), sent: false }),
  );
  const thing = { ...record(id, file.name, plan), sent: true };
  await remember(thing);
  return finish(thing, watch);
}

const record = (id: string, name: string, { user, project, title, kind }: Plan) => ({
  key: id,
  ...{ user, project, title, kind, name },
});
/** Only for finding it again after closing the page, so a full disk must not stop the upload. */
const remember = (thing: Upload) => keep('uploads', thing).catch(() => {});

/** Waits until the check for viruses is over. Nothing if the file never arrived in full. */
async function sweep(project: string, id: string, sent: boolean, { show, signal }: Watch) {
  const params = { path: { project_id: project, file_id: id } };
  const FILE = '/api/v1/projects/{project_id}/files/{file_id}' as const;
  const patient = <T>(work: () => Promise<T>) => through(work, show, signal);

  let file = await patient(() => ask(api.GET(FILE, { params })));
  if (file.status === 'waiting' && !sent) return undefined;
  // Safe to repeat. It also starts the check again if that was lost.
  if (file.status === 'waiting' || file.status === 'scanning') {
    show({ step: 'checking' });
    file = await patient(() => ask(api.POST(`${FILE}/complete`, { params })));
  }
  for (let wait = 1000; file.status === 'scanning'; wait = Math.min(wait + 500, 5000)) {
    await pause(wait, signal);
    file = await patient(() => ask(api.GET(FILE, { params })));
  }
  return file;
}

/** Goes on from wherever an upload is, also after the page was closed. */
export async function finish(thing: Upload, watch: Watch): Promise<Ending> {
  const { project, key, title, kind } = thing;
  const file = await sweep(project, key, thing.sent, watch);
  if (!file) return { cut: true };
  if (file.status !== 'clean') {
    await drop('uploads', key).catch(() => {});
    return { refused: file.reason ?? '' };
  }
  watch.show({ step: 'reading' });
  const make = () => makeDocument(project, kind as Kind, title, key);
  const document = await through(make, watch.show, watch.signal);
  await drop('uploads', key).catch(() => {});
  return { document };
}

/** Uploads that are not documents yet: those of this browser first, then those of any other. */
export async function unfinished(project: string, user: string) {
  const here = (await mine('uploads').catch(() => [])).filter((u) => u.project === project);
  const params = { path: { project_id: project } };
  const got = await Promise.all([
    ask(api.GET('/api/v1/projects/{project_id}/files', { params })),
    everyDocument(project),
  ]).catch(() => undefined);
  if (!got) return { here, elsewhere: [] }; // What this browser knows is enough to go on.
  const [files, documents] = got;
  // The PDF of a source is no chapter that waits to be brought in.
  const held = files.items.length
    ? await sourcesApi(project)
        .every()
        .catch(() => undefined)
    : undefined;
  const known = new Set([
    ...documents.map((d) => d.source_file_id),
    ...here.map((u) => u.key),
    ...(held?.items.map((one) => one.file_id) ?? []),
  ]);
  const elsewhere = files.items
    .filter((file) => ['waiting', 'scanning', 'clean'].includes(file.status) && !known.has(file.id))
    .map((file): Upload => {
      const plan = { user, project, title: titleFrom(file.name) || file.name, kind: 'proposal' };
      return { key: file.id, name: file.name, ...plan, sent: file.status !== 'waiting' };
    });
  return { here, elsewhere };
}
