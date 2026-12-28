import type { Refusal } from './api';
import type { components } from './api-types';
import { sameText, type Text, textOf } from './blocks';
import type { Draft } from './device-store';

export type Section = components['schemas']['SectionShown'];
export type Shelf = {
  keep: (draft: Pick<Draft, 'text' | 'base' | 'version' | 'tried'>) => Promise<void>;
  drop: () => Promise<void>;
};
export type Look = {
  state: 'saved' | 'saving' | 'offline' | 'failed';
  savedAt: string;
  problem?: Refusal;
  /** What someone else saved, when it differs from this text. Nothing is sent until one is chosen. */
  clash?: Section;
  /** The section was removed somewhere else. */
  gone: boolean;
  /** False if this browser refuses to keep a copy. */
  kept: boolean;
  /** Goes up when the text was replaced, so the editor must show it again. */
  turn: number;
};

export const PAUSE = 1000;
const LONGEST = 10_000;
const RETRY = [2000, 5000, 10_000, 30_000];
const live = new Set<Saver>();

/** Sends what is typed on this page. True if BRAINS has all of it. */
export async function saveAll(most = 8000): Promise<boolean> {
  const late = new Promise<boolean>((done) => setTimeout(() => done(false), most));
  const all = Promise.all([...live].map((saver) => saver.flush()));
  return Promise.race([all.then((done) => done.every(Boolean)), late]);
}

/**
 * Keeps one section safe: first on this device at every change, then with BRAINS after a pause.
 * It never sends over a version it has not seen.
 */
export class Saver {
  text: Text;
  version: number;
  look: Look;
  private base: Text;
  private tried: Text[] = [];
  private timer?: ReturnType<typeof setTimeout>;
  private since = 0;
  private failures = 0;
  private sending?: Promise<void>;
  private storing?: Promise<void>;
  private unstored = false;
  private closed = false;
  private readonly watchers = new Set<() => void>();

  constructor(
    section: Section,
    private readonly read: () => Promise<Section>,
    private readonly write: (text: Text, version: number) => Promise<Section>,
    private readonly shelf: Shelf,
    draft?: Draft,
  ) {
    this.base = draft?.base ?? textOf(section);
    this.text = draft?.text ?? this.base;
    this.version = draft?.version ?? section.row_version;
    this.tried = draft?.tried ?? [];
    this.look = { state: 'saved', savedAt: section.updated_at, gone: false, kept: true, turn: 0 };
    live.add(this);
    if (draft) this.changed();
  }

  get dirty() {
    return !sameText(this.text, this.base);
  }

  /** True while closing the page could lose something. */
  get atRisk() {
    return this.dirty && (!!this.storing || !this.look.kept);
  }

  readonly watch = (tell: () => void) => {
    this.watchers.add(tell);
    return () => this.watchers.delete(tell);
  };
  readonly now = () => this.look;

  private show(look: Partial<Look>) {
    this.look = { ...this.look, ...look };
    for (const tell of this.watchers) tell();
  }

  change(text: Text) {
    this.text = text;
    this.changed();
  }

  private changed() {
    this.store();
    if (!this.dirty) {
      clearTimeout(this.timer);
      if (!this.sending && !this.look.clash) this.show({ state: 'saved', problem: undefined });
      return;
    }
    if (this.look.clash || this.look.gone) return;
    if (this.look.state === 'saved') this.show({ state: 'saving' });
    this.since ||= Date.now();
    this.plan(Math.min(PAUSE, Math.max(0, this.since + LONGEST - Date.now())));
  }

  private plan(wait: number) {
    clearTimeout(this.timer);
    if (!this.closed) this.timer = setTimeout(() => this.flush(), wait);
  }

  /** One write at a time, and always of the newest text. */
  private store() {
    this.unstored = true;
    this.storing ??= (async () => {
      while (this.unstored) {
        this.unstored = false;
        const { text, base, version, tried } = this;
        const kept = await (this.dirty
          ? this.shelf.keep({ text, base, version, tried })
          : this.shelf.drop()
        ).then(
          () => true,
          () => false,
        );
        if (kept !== this.look.kept) this.show({ kept });
      }
      this.storing = undefined;
    })();
  }

  /** Sends now. True if BRAINS has this text. */
  async flush(): Promise<boolean> {
    clearTimeout(this.timer);
    this.sending ??= this.send().finally(() => {
      this.sending = undefined;
    });
    await this.sending;
    await this.storing;
    return !this.dirty;
  }

  private async send() {
    let turns = 0;
    while (this.dirty && !this.look.clash && !this.look.gone && !this.closed) {
      const sent = this.text;
      if (this.look.state !== 'offline') this.show({ state: 'saving' });
      this.since = 0;
      this.tried = [...this.tried, sent].slice(-3);
      this.store(); // If the page closes now, the next one knows that this may have arrived.
      try {
        const got = await this.write(sent, this.version);
        this.accept(got, sent);
      } catch (error) {
        const refusal = error as Refusal;
        try {
          if (refusal.status !== 412 || ++turns > 5) throw error;
          await this.compare();
        } catch (problem) {
          return this.fail(problem as Refusal);
        }
      }
    }
  }

  private accept(got: Section, base: Text) {
    this.version = got.row_version;
    this.base = base;
    this.tried = [];
    this.failures = 0;
    this.store();
    this.show({
      state: this.dirty ? 'saving' : 'saved',
      savedAt: got.updated_at,
      problem: undefined,
    });
  }

  /** The version moved on. That may be a new place in the list, or an answer that got lost. */
  private async compare() {
    const theirs = await this.read();
    const text = textOf(theirs);
    if ([this.base, this.text, ...this.tried].some((ours) => sameText(ours, text))) {
      return this.accept(theirs, text);
    }
    this.show({ state: 'failed', clash: theirs, problem: undefined });
  }

  private fail(problem: Refusal) {
    const { status } = problem;
    if (status === 404) return this.show({ state: 'failed', gone: true, problem: undefined });
    if (typeof status !== 'number') console.error(problem);
    this.show({ state: status === 0 ? 'offline' : 'failed', problem });
    // Asking again helps only if the connection or the server was the trouble, not the text.
    const passing = status === 0 || status === 429 || status >= 500;
    if (passing) this.plan(RETRY[Math.min(this.failures++, RETRY.length - 1)] ?? PAUSE);
  }

  /** Looks for changes made elsewhere. Text that was typed here is sent instead. */
  async sync(): Promise<void> {
    if (this.closed || this.look.clash || this.look.gone) return;
    if (this.dirty || this.sending) {
      await this.flush();
      return;
    }
    const before = this.text;
    try {
      const theirs = await this.read();
      if (this.text !== before || this.sending || this.closed) return;
      if (sameText(textOf(theirs), before)) this.accept(theirs, before);
      else this.replace(theirs);
    } catch (error) {
      if ((error as Refusal).status === 404) this.show({ gone: true });
    }
  }

  private replace(section: Section) {
    this.text = textOf(section);
    this.accept(section, this.text);
    this.show({ clash: undefined, turn: this.look.turn + 1 });
  }

  /** The person compared the two, and chose this text. */
  async keepMine(): Promise<void> {
    const { clash } = this.look;
    if (!clash) return;
    this.version = clash.row_version;
    this.base = textOf(clash);
    this.tried = [];
    this.show({ clash: undefined });
    this.store();
    await this.flush();
  }

  /** The person compared the two, and chose the other one. */
  takeTheirs() {
    if (this.look.clash) this.replace(this.look.clash);
  }

  /** The person no longer wants this text. */
  async forget(): Promise<void> {
    this.text = this.base;
    this.store();
    this.stop();
    await this.storing;
  }

  /** Nothing is sent or kept by this page any more. What this device holds stays. */
  stop() {
    clearTimeout(this.timer);
    this.closed = true;
    live.delete(this);
  }
}
