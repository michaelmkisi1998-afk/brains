/**
 * What this browser keeps for one person until BRAINS has it: text that was typed but not sent,
 * and uploads on their way. Another person who uses this browser must never find any of it.
 */
import type { Text } from './blocks';

export type Draft<T = Text> = {
  key: string;
  user: string;
  /** The open page that is still working on this text. */
  page: string;
  project: string;
  document: string;
  section: string;
  text: T;
  /** What the text was changed from, and the version it had. */
  base: T;
  version: number;
  /** Texts that were sent without an answer, so BRAINS may have one of them. */
  tried: T[];
  at: string;
};
export type Upload = {
  key: string;
  user: string;
  project: string;
  name: string;
  title: string;
  kind: string;
  /** The store has all of it. */
  sent: boolean;
};
type Kinds = { drafts: Draft; uploads: Upload };
type Kind = keyof Kinds;
const KINDS: Kind[] = ['drafts', 'uploads'];

let current: string | undefined;
let opened: Promise<IDBDatabase> | undefined;
const news = typeof BroadcastChannel === 'undefined' ? undefined : new BroadcastChannel('brains');
let onOther = () => {};

function open(): Promise<IDBDatabase> {
  opened ??= new Promise<IDBDatabase>((resolve, reject) => {
    const ask = indexedDB.open('brains', 1);
    ask.onupgradeneeded = () => {
      for (const kind of KINDS) ask.result.createObjectStore(kind, { keyPath: 'key' });
    };
    ask.onsuccess = () => resolve(ask.result);
    ask.onerror = () => reject(ask.error);
  });
  opened.catch(() => {
    opened = undefined;
  });
  return opened;
}

/** One step that happens as a whole or not at all, even if the browser closes. */
async function change<T>(kind: Kind, work: (store: IDBObjectStore) => IDBRequest<T> | undefined) {
  const db = await open();
  return new Promise<T | undefined>((resolve, reject) => {
    const step = db.transaction(kind, 'readwrite', { durability: 'strict' });
    const asked = work(step.objectStore(kind));
    step.oncomplete = () => resolve(asked?.result);
    step.onabort = () => reject(step.error);
  });
}

const everything = async <K extends Kind>(kind: K) =>
  ((await change(kind, (store) => store.getAll())) ?? []) as Kinds[K][];

export async function keep<K extends Kind>(kind: K, thing: Kinds[K]): Promise<void> {
  if (thing.user !== current) return; // This person signed out while it was being written.
  await change(kind, (store) => store.put(thing));
}

export async function drop(kind: Kind, key: string): Promise<void> {
  await change(kind, (store) => {
    store.delete(key);
    return undefined;
  });
}

/** Everything of this kind that belongs to the person who is signed in, newest first. */
export async function mine<K extends Kind>(kind: K): Promise<Kinds[K][]> {
  return (await everything(kind)).filter((thing) => thing.user === current);
}

/** Moves a draft to this page. Only one page can get it, so it is never sent twice. */
export async function takeOver(draft: Draft, key: string, page: string): Promise<Draft | null> {
  const moved = { ...draft, key, page };
  let got = false;
  await change('drafts', (store) => {
    const asked = store.get(draft.key);
    asked.onsuccess = () => {
      if (!asked.result || draft.user !== current) return;
      got = true;
      store.delete(draft.key);
      store.put(moved);
    };
    return undefined;
  });
  return got ? moved : null;
}

async function clean() {
  for (const kind of KINDS) {
    await change(kind, (store) => {
      const asked = store.openCursor();
      asked.onsuccess = () => {
        const at = asked.result;
        if (!at) return;
        if ((at.value as Draft).user !== current) at.delete();
        at.continue();
      };
      return undefined;
    });
  }
}

/** From now on this browser holds only this person's work. Nobody's, if no one is signed in. */
export async function belongsTo(user: string | undefined): Promise<void> {
  if (user !== current) {
    current = user;
    news?.postMessage(user ?? '');
  }
  await clean();
}

/** What to do when somebody signs out, or someone else signs in, in another tab. */
export function onOtherPerson(act: () => void) {
  onOther = act;
}
news?.addEventListener('message', ({ data }) => {
  const user = data || undefined;
  if (!current || user === current) return;
  current = user;
  clean().catch(() => {});
  onOther();
});

/** Tells other tabs that this page is alive, until the function it gives back is called. */
export function holdPage(page: string): () => void {
  let release = () => {};
  const held = new Promise<void>((done) => {
    release = done;
  });
  navigator.locks?.request(`brains-${page}`, () => held).catch(() => {});
  return release;
}

/** Pages that are known to have closed. A page never comes back under the same name. */
const gone = new Set<string>();

/** True if that page is closed. A browser may need a moment to let go of one that just closed. */
async function closed(page: string): Promise<boolean> {
  if (!navigator.locks || gone.has(page)) return true;
  const signal = AbortSignal.timeout(1000);
  return navigator.locks.request(`brains-${page}`, { signal }, () => true).catch(() => false);
}

/** Drafts whose page was closed before BRAINS had them. `here` is the page that asks. */
export async function leftBehind(document: string, here = ''): Promise<Draft[]> {
  const drafts = (await mine('drafts')).filter(
    (draft) => draft.document === document && draft.page !== here,
  );
  const pages = [...new Set(drafts.map((draft) => draft.page))];
  const free = new Map(await Promise.all(pages.map(async (p) => [p, await closed(p)] as const)));
  return drafts.filter((draft) => free.get(draft.page)).sort((a, b) => b.at.localeCompare(a.at));
}

/** Tells when another page that holds text of this document has closed, however long that takes. */
export async function whenOthersClose(
  document: string,
  here: string,
  then: () => void,
  signal: AbortSignal,
) {
  const drafts = (await mine('drafts')).filter((d) => d.document === document && d.page !== here);
  for (const page of new Set(drafts.map((draft) => draft.page))) {
    const left = () => {
      gone.add(page);
      then();
    };
    navigator.locks?.request(`brains-${page}`, { signal }, left).catch(() => {});
  }
}
