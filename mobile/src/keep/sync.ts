import type { components } from '../../../web/lib/api-types';
import { call, type Fields, isFields, Offline, Refusal, unknownAnswer } from './call';
import { tokenOf } from './join';
import type { Phone } from './ports';
import type { Definition, Limits } from './record';
import type { Me, Said, Seat, Trouble, Waiting } from './store';
import { Unreadable, type Vault } from './vault';

type S = components['schemas'];
export type Outcome = {
  /** There was no connection, or it broke off, so not everything was sent. */
  offline: boolean;
  /** Files are being checked at base, so asking again soon is worth it. */
  checking: boolean;
  /** Seconds until the base wants to hear from us again. */
  wait: number;
  /** How many minutes the clock of this phone is off, if the server said what time it is. */
  clock: number | null;
};

const SAVED = ['accepted', 'already_saved', 'conflict'];
const REFUSED = ['damaged', 'too_large', 'unknown_form', 'id_taken'];
const AT_ONCE = 50;
/** The most that JSON inside JSON grows, and the names around each record. */
const GROWS = 2;
const NAMES = 200;
/** After so many files in a row that did not get through, the others wait for the next sync. */
const FAILURES = 3;

/**
 * Sends what is on the phone. It may stop at any point, and starting again is always safe: a
 * record that the server has already is told so, and nothing is deleted before the server says that
 * it is complete.
 */
export class Sync {
  private running?: Promise<Outcome>;
  /** Until when each kind of request must rest, by a clock that nobody can change. */
  private readonly rests = new Map<string, number>();
  /** Whether all the work of this seat had its turn. If not, this sync is not a good one. */
  private whole = true;
  private out: Outcome = { offline: false, checking: false, wait: 0, clock: null };

  constructor(
    private readonly phone: Phone,
    private readonly vault: Vault,
    private readonly changed: () => void = () => {},
  ) {}

  /** Only one at a time. A second call waits for the first. */
  run(): Promise<Outcome> {
    this.running ??= this.every().finally(() => {
      this.running = undefined;
    });
    return this.running;
  }

  private async every(): Promise<Outcome> {
    this.out = { offline: false, checking: false, wait: 0, clock: null };
    const { store } = this.vault;
    for (const seat of await store.seats()) {
      let trouble: Trouble | null = null;
      this.whole = true;
      try {
        trouble = await this.seat(seat);
      } catch (error) {
        if (error instanceof Offline) {
          this.out.offline = true;
          return this.out;
        }
        if (!(error instanceof Refusal)) throw error;
        trouble = error.trouble;
      }
      if (trouble || this.whole) await store.ended(seat.id, trouble, this.phone.now());
      this.changed();
    }
    return this.out;
  }

  private async seat(seat: Seat): Promise<Trouble | null> {
    const { store } = this.vault;
    const token = await this.phone.safe.get(tokenOf(seat.id));
    if (!token) throw signedOut();
    const ask: Ask = async (method, path, body) => {
      try {
        const reply = await call(this.phone.network, method, path, token, body);
        this.setClock(reply.date);
        return reply.body;
      } catch (error) {
        throw error instanceof Refusal && error.status === 401 ? signedOut() : error;
      }
    };
    let trouble: Trouble | null = null;
    /** A refusal of one kind of work never holds up the next kind, unless the way in is closed. */
    const part = async (name: string, work: () => Promise<void>) => {
      const rest = (this.rests.get(`${seat.id} ${name}`) ?? 0) - performance.now();
      if (rest > 0) {
        this.out.wait = Math.max(this.out.wait, Math.ceil(rest / 1000));
        this.whole = false;
        return;
      }
      try {
        await work();
      } catch (error) {
        if (!(error instanceof Refusal) || [401, 403].includes(error.status)) throw error;
        trouble ??= error.trouble;
        if (error.status !== 429) return;
        const wait = error.wait ?? 60;
        this.rests.set(`${seat.id} ${name}`, performance.now() + wait * 1000);
        this.out.wait = Math.max(this.out.wait, wait);
      }
    };
    let me: Me | undefined;
    await part('me', async () => {
      me = readMe(await ask('GET', '/me'));
      await store.heard(seat.id, me);
      this.changed();
    });
    if (!me) return trouble;
    const { limits, state, maintenance } = me;
    await part('records', () => this.records(seat.id, limits, ask));
    if (state === 'active' && !maintenance)
      await part('forms', async () => {
        for (const id of await store.missingForms(seat.id)) {
          const form = await ask('GET', `/forms/${id}`);
          if (typeof form.checksum !== 'string' || !isFields(form.definition))
            throw unknownAnswer(200);
          const definition = form.definition as unknown as Definition;
          await store.gotForm(seat.id, id, form.checksum, definition);
          this.changed();
        }
      });
    // Last, because large files on a slow network can take very long.
    await part('files', () => this.files(seat.id, ask));
    await part('standing', () => this.standing(seat.id, ask));
    return trouble;
  }

  private setClock(date: string | null): void {
    const theirs = Date.parse(date ?? '');
    if (!Number.isNaN(theirs))
      this.out.clock = Math.round((this.phone.now().getTime() - theirs) / 60_000);
  }

  // Records

  private async records(seat: string, limits: Limits, ask: Ask): Promise<void> {
    const most = Math.min(limits.records, AT_ONCE);
    const bytes = Math.floor((limits.batch_bytes - most * NAMES) / GROWS);
    const tried: string[] = [];
    for (;;) {
      const batch = await this.vault.store.nextRecords(seat, most, bytes, tried);
      if (!batch.length) return;
      tried.push(...batch.map((one) => one.id));
      await this.send(batch, ask);
    }
  }

  private async send(batch: Waiting[], ask: Ask): Promise<void> {
    const { store } = this.vault;
    let results: unknown;
    try {
      ({ results } = await ask('POST', '/records', { records: batch }));
    } catch (error) {
      if (!(error instanceof Refusal) || error.status !== 413) throw error;
      const [first] = batch;
      if (batch.length === 1 && first) return store.needsAttention(first.id, 'too_large');
      const half = Math.ceil(batch.length / 2);
      await this.send(batch.slice(0, half), ask);
      return this.send(batch.slice(half), ask);
    }
    if (!Array.isArray(results)) throw unknownAnswer(200);
    for (const sent of batch) {
      const said = results.find((one) => isFields(one) && one.id === sent.id);
      if (!said) continue;
      if (SAVED.includes(said.status)) await this.arrived(said, sent);
      // Anything else, such as "try_again" or a word that is newer than this app, means: keep it
      // and send it again next time.
      else if (said.status === 'refused')
        await store.needsAttention(
          sent.id,
          REFUSED.includes(said.reason) ? said.reason : 'refused',
        );
      this.changed();
    }
  }

  /** Believes only what is said about this very text. */
  private async arrived(said: Fields, sent: { id: string; sha256: string }): Promise<void> {
    if (said.sha256 !== sent.sha256 || !Array.isArray(said.media)) return;
    await this.note({ ...sent, complete: said.complete === true, media: said.media, every: true });
  }

  private async note({ id, sha256, complete, media, every }: Said): Promise<void> {
    this.out.checking ||= media.some((one) => one.state === 'checking');
    const gone = await this.vault.store.arrived({ id, sha256, complete, media, every });
    await this.vault.remove(gone);
    this.changed();
  }

  private async standing(seat: string, ask: Ask): Promise<void> {
    const { store } = this.vault;
    const records = await store.atBase(seat);
    this.out.checking = false;
    for (let n = 0; n < records.length; n += AT_ONCE) {
      const some = records.slice(n, n + AT_ONCE);
      const { results } = await ask('POST', '/records/standing', { records: some });
      if (!Array.isArray(results)) throw unknownAnswer(200);
      for (const one of some) {
        const said = results.find((r) => isFields(r) && r.id === one.id && r.sha256 === one.sha256);
        if (said?.saved === false) await store.notAtBase(one.id, one.sha256);
        else if (said?.saved === true) await this.arrived(said, one);
      }
    }
  }

  // Files

  private async files(seat: string, ask: Ask): Promise<void> {
    const { store } = this.vault;
    let failures = 0;
    for (const file of await store.filesToSend(seat)) {
      if (failures === FAILURES) return;
      const name = {
        ...{ record_id: file.record, record_sha256: file.record_sha256 },
        ...{ question_key: file.question, sha256: file.sha256 },
      };
      const heard = async (path: string, body: Fields) => {
        const said = await ask('POST', path, body);
        if (said.sha256 !== file.sha256 || said.question_key !== file.question)
          throw unknownAnswer(200);
        const media = [said as unknown as S['MediaStanding']];
        const record = { id: file.record, sha256: file.record_sha256 };
        await this.note({ ...record, complete: said.complete === true, media, every: false });
        return said;
      };
      try {
        const { upload } = await heard('/media', { ...name, type: file.type, bytes: file.bytes });
        if (!isFields(upload) || typeof upload.url !== 'string') continue;
        const bytes = await this.vault.unseal(file);
        if (await this.put(upload.url, bytes)) {
          failures = 0;
          await heard('/media/confirm', name);
        } else {
          failures += 1;
          this.whole = false;
          this.out.offline = true;
        }
      } catch (error) {
        // 404: the base has lost the record. Asking for its standing puts that right.
        if (error instanceof Refusal && error.status === 404) continue;
        const stuck = error instanceof Refusal && [413, 422].includes(error.status);
        if (!stuck && !(error instanceof Unreadable)) throw error;
        await store.needsAttention(file.record, 'file_stuck', file.name);
      }
    }
  }

  /**
   * False if it did not get there: the store is down, the link is too old, or the file is too large
   * for this network. If there is no connection at all, the next request to the base says so.
   */
  private async put(url: string, bytes: Uint8Array): Promise<boolean> {
    const status = await this.phone.network.put(url, bytes).catch(() => 0);
    return status >= 200 && status < 300;
  }
}

type Ask = (method: 'GET' | 'POST', path: string, body?: unknown) => Promise<Fields>;

const signedOut = () => new Refusal(401, { type: 'signed_out', title: '', detail: '', action: '' });

/** Only what this app knows how to use. More may come with a newer server. */
function readMe(body: Fields): Me {
  const me = body as unknown as Me;
  const counts = [me.limits?.records, me.limits?.record_bytes, me.limits?.batch_bytes];
  const more = [me.limits?.media_bytes, me.limits?.group_rows, me.limits?.group_answers];
  const numbers = [...counts, ...more, me.limits?.record_files];
  const texts = [me.operator_name, me.study, me.state, me.maintenance];
  const fits =
    Array.isArray(me.forms) &&
    numbers.every((one) => typeof one === 'number' && one > 0) &&
    texts.every((one) => typeof one === 'string');
  if (!fits) throw unknownAnswer(200);
  return me;
}
