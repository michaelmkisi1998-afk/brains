import type { components } from '../../../web/lib/api-types';
import { NOTHING } from '../../../web/lib/respond';
import type { MediaType } from './clean';
import type { Ciphers, Database, Value } from './ports';
import { type Definition, type Filled, filesIn, type Limits, stamp, textOf, utf8 } from './record';

type S = components['schemas'];
export type Me = S['WhoAmI'];
export type Trouble = { type: string; title: string; detail: string; action: string };

/** One operator of one study. A phone can hold several. */
export type Seat = {
  id: string;
  operator: string;
  study: string;
  state: string;
  maintenance: string;
  limits: Limits;
  /** Why the last sync did not end well. */
  trouble: Trouble | null;
  /** Which of LOCKED holds, until the base says yes again. Other trouble never lifts it. */
  locked: string | null;
  synced_at: string | null;
};
export type FormLine = {
  id: string;
  seat: string;
  title: string;
  number: number;
  target: number | null;
  open: number;
  /** 0 while the phone still has to fetch the form. */
  ready: number;
  /** Finished here, refusals left out. */
  done: number;
  /** Those that left the phone for the base, refusals too. */
  cleared: number;
};
export type Draft = {
  id: string;
  seat: string;
  form: string;
  language: string;
  filled: Filled;
  started_at: string;
};
export type DraftLine = Omit<Draft, 'filled'> & { title: string };
export type RecordLine = {
  id: string;
  seat: string;
  title: string;
  finished_at: string;
  at_base: number;
  reason: string | null;
};
export type Waiting = { id: string; sha256: string; text: string };
export type FileRow = {
  name: string;
  record: string;
  question: string;
  sha256: string;
  type: MediaType;
  bytes: number;
  state: 'here' | 'checking' | 'arrived' | 'refused' | 'stuck';
};
export type NewFile = Pick<FileRow, 'name' | 'question' | 'sha256' | 'type' | 'bytes'>;
/** What the server says about one record. `media` is every file of it, or only one. */
export type Said = {
  id: string;
  sha256: string;
  complete: boolean;
  media: { question_key: string; sha256: string; state: string }[];
  every: boolean;
};

/** Each step runs once. Only ever add to the end: phones stay in use for months. */
const STEPS = [
  `CREATE TABLE seats (
     id TEXT PRIMARY KEY, operator TEXT NOT NULL, study TEXT NOT NULL,
     state TEXT NOT NULL DEFAULT 'active', maintenance TEXT NOT NULL DEFAULT '',
     limits TEXT, trouble TEXT, locked TEXT, synced_at TEXT) STRICT;
   CREATE TABLE forms (
     seat TEXT NOT NULL REFERENCES seats (id), id TEXT NOT NULL, title TEXT NOT NULL,
     number INTEGER NOT NULL, target INTEGER, open INTEGER NOT NULL, checksum TEXT NOT NULL,
     held TEXT, definition TEXT, cleared INTEGER NOT NULL DEFAULT 0,
     refusals INTEGER NOT NULL DEFAULT 0,
     PRIMARY KEY (seat, id)) STRICT;
   CREATE TABLE drafts (
     id TEXT PRIMARY KEY, seat TEXT NOT NULL, form TEXT NOT NULL, language TEXT NOT NULL,
     filled TEXT NOT NULL, started_at TEXT NOT NULL,
     FOREIGN KEY (seat, form) REFERENCES forms (seat, id)) STRICT;
   CREATE TABLE records (
     id TEXT PRIMARY KEY, seat TEXT NOT NULL, form TEXT NOT NULL, sha256 TEXT NOT NULL,
     text TEXT NOT NULL, size INTEGER NOT NULL, finished_at TEXT NOT NULL,
     refused INTEGER NOT NULL, at_base INTEGER NOT NULL DEFAULT 0, reason TEXT,
     FOREIGN KEY (seat, form) REFERENCES forms (seat, id)) STRICT;
   CREATE TABLE files (
     name TEXT PRIMARY KEY, record TEXT NOT NULL, question TEXT NOT NULL, sha256 TEXT NOT NULL,
     type TEXT NOT NULL, bytes INTEGER NOT NULL, state TEXT NOT NULL DEFAULT 'here') STRICT;
   CREATE INDEX files_of_record ON files (record);
   CREATE TABLE notes (name TEXT PRIMARY KEY, value TEXT NOT NULL) STRICT;`,
];

/**
 * Nothing new may begin: HQ or the researcher closed the seat, or this phone has to join again.
 * What is on the phone stays, and a draft can be finished.
 */
const LOCKED = ['banned', 'paused', 'signed_out'];
const STATES: Record<string, FileRow['state']> = {
  ...{ needed: 'here', checking: 'checking', arrived: 'arrived', refused: 'refused' },
};

export class NotAllowed extends Error {}
/** The answer names a file that this phone does not have. */
export class FileMissing extends Error {
  constructor(
    readonly question: string,
    readonly sha256: string,
  ) {
    super('file_missing');
  }
}

/**
 * Everything on the phone, in one encrypted database.
 *
 * All work waits in one line. Otherwise, what one screen asks could slip into the middle of what
 * another one saves.
 */
export class Store {
  private line: Promise<unknown> = Promise.resolve();

  private constructor(private readonly db: Database) {}

  static async open(db: Database): Promise<Store> {
    // FULL: what was saved is still there after a sudden loss of power.
    await db.exec('PRAGMA journal_mode = WAL; PRAGMA synchronous = FULL; PRAGMA foreign_keys = ON');
    const store = new Store(db);
    const [found] = await db.all<{ user_version: number }>('PRAGMA user_version');
    for (let n = found?.user_version ?? 0; n < STEPS.length; n++)
      await store.save(() => db.exec(`${STEPS[n]}; PRAGMA user_version = ${n + 1}`));
    return store;
  }

  private turn<T>(work: () => Promise<T>): Promise<T> {
    const mine = this.line.then(work);
    this.line = mine.catch(() => undefined);
    return mine;
  }

  private read<T>(sql: string, ...values: Value[]): Promise<T[]> {
    return this.turn(() => this.db.all<T>(sql, ...values));
  }

  /** All of it, or nothing. */
  private save<T>(work: (db: Database) => Promise<T>): Promise<T> {
    return this.turn(async () => {
      await this.db.exec('BEGIN IMMEDIATE');
      try {
        const done = await work(this.db);
        await this.db.exec('COMMIT');
        return done;
      } catch (error) {
        await this.db.exec('ROLLBACK').catch(() => undefined);
        throw error;
      }
    });
  }

  // Studies

  async seats(): Promise<Seat[]> {
    const rows = await this.read<Seat & { limits: string; trouble: string | null }>(
      'SELECT * FROM seats ORDER BY study, id',
    );
    return rows.map((row) => ({
      ...row,
      limits: JSON.parse(row.limits ?? 'null'),
      trouble: JSON.parse(row.trouble ?? 'null'),
    }));
  }

  join(id: string, operator: string, study: string): Promise<void> {
    return this.save((db) =>
      db.run(
        `INSERT INTO seats (id, operator, study) VALUES (?, ?, ?) ON CONFLICT (id)
         DO UPDATE SET operator = excluded.operator, study = excluded.study, trouble = NULL,
         locked = NULL`,
        ...[id, operator, study],
      ),
    );
  }

  /** What the server says about this operator and the forms. A form is never thrown away here. */
  heard(seat: string, me: Me): Promise<void> {
    return this.save(async (db) => {
      await db.run(
        `UPDATE seats SET operator = ?, study = ?, state = ?, maintenance = ?, limits = ?,
         trouble = iif(locked IS NULL, trouble, NULL), locked = NULL WHERE id = ?`,
        ...[me.operator_name, me.study, me.state, me.maintenance, JSON.stringify(me.limits), seat],
      );
      await db.run('UPDATE forms SET open = 0 WHERE seat = ?', seat);
      for (const form of me.forms)
        await db.run(
          `INSERT INTO forms (seat, id, title, number, target, open, checksum)
           VALUES (?, ?, ?, ?, ?, ?, ?) ON CONFLICT (seat, id) DO UPDATE SET
           title = excluded.title, target = excluded.target, open = excluded.open,
           checksum = excluded.checksum`,
          ...[seat, form.id, form.title, form.number, form.target, Number(form.open)],
          form.checksum,
        );
    });
  }

  ended(seat: string, trouble: Trouble | null, now: Date): Promise<void> {
    return this.save((db) =>
      db.run(
        `UPDATE seats SET trouble = ?, locked = coalesce(?, locked),
         synced_at = iif(?, synced_at, ?) WHERE id = ?`,
        trouble && JSON.stringify(trouble),
        trouble && LOCKED.includes(trouble.type) ? trouble.type : null,
        ...[Number(!!trouble), stamp(now), seat],
      ),
    );
  }

  // Forms

  forms(): Promise<FormLine[]> {
    return this.read(
      `SELECT f.id, f.seat, f.title, f.number, f.target, f.open,
         f.definition IS NOT NULL AS ready, f.cleared, f.cleared - f.refusals + (SELECT count(*) FROM records r
           WHERE r.seat = f.seat AND r.form = f.id AND r.refused = 0) AS done
       FROM forms f ORDER BY f.title, f.number`,
    );
  }

  async missingForms(seat: string): Promise<string[]> {
    const rows = await this.read<{ id: string }>(
      'SELECT id FROM forms WHERE seat = ? AND open = 1 AND checksum IS NOT held',
      seat,
    );
    return rows.map((row) => row.id);
  }

  gotForm(seat: string, id: string, checksum: string, definition: Definition): Promise<void> {
    return this.save((db) =>
      db.run(
        'UPDATE forms SET definition = ?, held = ? WHERE seat = ? AND id = ?',
        ...[JSON.stringify(definition), checksum, seat, id],
      ),
    );
  }

  async definition(seat: string, form: string): Promise<Definition> {
    const [row] = await this.read<{ definition: string | null }>(
      'SELECT definition FROM forms WHERE seat = ? AND id = ?',
      ...[seat, form],
    );
    if (!row?.definition) throw new NotAllowed('not_ready');
    return JSON.parse(row.definition);
  }

  // Drafts

  start(draft: Omit<Draft, 'filled'>): Promise<void> {
    return this.save(async (db) => {
      const [form] = await db.all<{ open: number; locked: string | null }>(
        `SELECT f.open, s.locked FROM forms f JOIN seats s ON s.id = f.seat
         WHERE f.seat = ? AND f.id = ? AND f.definition IS NOT NULL`,
        ...[draft.seat, draft.form],
      );
      if (!form?.open || form.locked) throw new NotAllowed('closed');
      const { id, seat, language, started_at } = draft;
      await db.run(
        `INSERT INTO drafts (id, seat, form, language, filled, started_at)
         VALUES (?, ?, ?, ?, ?, ?)`,
        ...[id, seat, draft.form, language, JSON.stringify(NOTHING), started_at],
      );
    });
  }

  drafts(): Promise<DraftLine[]> {
    return this.read(
      `SELECT d.id, d.seat, d.form, d.language, d.started_at, f.title FROM drafts d
       JOIN forms f ON f.seat = d.seat AND f.id = d.form ORDER BY d.started_at`,
    );
  }

  async draft(id: string): Promise<Draft | undefined> {
    const [row] = await this.read<Draft & { filled: string }>(
      'SELECT * FROM drafts WHERE id = ?',
      id,
    );
    return row && { ...row, filled: JSON.parse(row.filled) };
  }

  /** Gives the names of the sealed files that nothing needs any more. */
  saveDraft(id: string, filled: Filled, language: string, added?: NewFile): Promise<string[]> {
    return this.save(async (db) => {
      const text = JSON.stringify(filled);
      const [there] = await db.all('SELECT 1 FROM drafts WHERE id = ?', id);
      if (!there) throw new NotAllowed('gone');
      await db.run(
        'UPDATE drafts SET filled = ?, language = ? WHERE id = ?',
        ...[text, language, id],
      );
      if (added)
        await db.run(
          `INSERT INTO files (name, record, question, sha256, type, bytes)
           VALUES (?, ?, ?, ?, ?, ?)`,
          ...[added.name, id, added.question, added.sha256, added.type, added.bytes],
        );
      return drop(db, 'record = ? AND instr(?, sha256) = 0', id, text);
    });
  }

  /**
   * The draft becomes a record: its exact text, its checksum and its files, all in one step. Safe
   * to repeat. It stays a draft if a file that it names is not here: the base would wait for it for
   * ever.
   */
  async finish(
    id: string,
    filled: Filled,
    now: Date,
    version: string,
    ciphers: Ciphers,
  ): Promise<string[]> {
    const draft = await this.draft(id);
    if (!draft) return [];
    const form = await this.definition(draft.seat, draft.form);
    const text = textOf(draft, form, filled, now, version);
    const bytes = utf8(text);
    const sha256 = await ciphers.sha256(bytes);
    const named = filesIn(form, JSON.parse(text).answers);
    return this.save(async (db) => {
      const [there] = await db.all('SELECT 1 FROM drafts WHERE id = ?', id);
      if (!there) return [];
      const files = await db.all<FileRow>('SELECT * FROM files WHERE record = ?', id);
      const here = new Set(files.map((file) => `${file.question} ${file.sha256}`));
      for (const one of named)
        if (!here.has(one)) throw new FileMissing(...(one.split(' ') as [string, string]));
      await db.run(
        `INSERT INTO records (id, seat, form, sha256, text, size, finished_at, refused)
         VALUES (?, ?, ?, ?, ?, ?, ?, ?)`,
        ...[id, draft.seat, draft.form, sha256, text, bytes.length, stamp(now)],
        Number(filled.consent === false),
      );
      await db.run('DELETE FROM drafts WHERE id = ?', id);
      const unnamed = `record = ? AND question || ' ' || sha256 NOT IN (SELECT value FROM json_each(?))`;
      return drop(db, unnamed, id, JSON.stringify([...named]));
    });
  }

  /** Only after a clear warning: nobody has these answers but this phone. */
  discardDraft(id: string): Promise<string[]> {
    return this.save(async (db) => {
      await db.run('DELETE FROM drafts WHERE id = ?', id);
      return drop(db, 'record = ?', id);
    });
  }

  // Records

  records(): Promise<RecordLine[]> {
    return this.read(
      `SELECT r.id, r.seat, r.finished_at, r.at_base, r.reason, f.title FROM records r
       JOIN forms f ON f.seat = r.seat AND f.id = r.form ORDER BY r.finished_at`,
    );
  }

  /** The next ones to send, leaving out those that had their turn in this sync. */
  nextRecords(seat: string, most: number, bytes: number, tried: string[]): Promise<Waiting[]> {
    return this.read(
      `SELECT id, sha256, text FROM (
         SELECT *, sum(size) OVER (ORDER BY finished_at, id) AS sum,
           row_number() OVER (ORDER BY finished_at, id) AS n
         FROM records WHERE seat = ? AND at_base = 0 AND reason IS NULL
           AND id NOT IN (SELECT value FROM json_each(?)))
       WHERE n = 1 OR (n <= ? AND sum <= ?) ORDER BY n`,
      ...[seat, JSON.stringify(tried), most, bytes],
    );
  }

  atBase(seat: string): Promise<{ id: string; sha256: string }[]> {
    return this.read('SELECT id, sha256 FROM records WHERE seat = ? AND at_base = 1', seat);
  }

  /** The smallest first, so that a few that are too large for the network never hold up the rest. */
  filesToSend(seat: string): Promise<(FileRow & { record_sha256: string })[]> {
    return this.read(
      `SELECT f.*, r.sha256 AS record_sha256 FROM files f JOIN records r ON r.id = f.record
       WHERE r.seat = ? AND r.at_base = 1 AND f.state = 'here' ORDER BY f.bytes, f.name`,
      seat,
    );
  }

  /** Waits for a person: the base refused it, or this file of it cannot be read or sent. */
  needsAttention(id: string, reason: string, file?: string): Promise<void> {
    return this.save(async (db) => {
      await db.run('UPDATE records SET reason = ? WHERE id = ?', reason, id);
      if (file) await db.run("UPDATE files SET state = 'stuck' WHERE name = ?", file);
    });
  }

  tryAgain(id: string): Promise<void> {
    return this.save(async (db) => {
      await db.run('UPDATE records SET reason = NULL WHERE id = ?', id);
      await db.run("UPDATE files SET state = 'here' WHERE record = ? AND state <> 'arrived'", id);
    });
  }

  /** The base does not have it after all, such as after a backup was brought back. */
  notAtBase(id: string, sha256: string): Promise<void> {
    return this.save(async (db) => {
      const mine = 'id = ? AND sha256 = ?';
      await db.run(`UPDATE records SET at_base = 0 WHERE ${mine}`, id, sha256);
      await db.run("UPDATE files SET state = 'here' WHERE record = ?", id);
    });
  }

  /**
   * Notes what the server has. The record leaves the phone only if the server says that it is
   * complete and has named every file as arrived. Gives the sealed files that may go.
   */
  arrived(said: Said): Promise<string[]> {
    return this.save(async (db) => {
      const { id, sha256, complete, media, every } = said;
      const [record] = await db.all<{
        seat: string;
        form: string;
        refused: number;
        reason: string | null;
      }>(
        'SELECT seat, form, refused, reason FROM records WHERE id = ? AND sha256 = ?',
        ...[id, sha256],
      );
      if (!record) return [];
      for (const one of media) {
        const state = STATES[one.state];
        // "needed" is no news about a file that this phone cannot send.
        if (state)
          await db.run(
            `UPDATE files SET state = ? WHERE record = ? AND question = ? AND sha256 = ?
             AND (state <> 'stuck' OR ? <> 'here')`,
            ...[state, id, one.question_key, one.sha256, state],
          );
      }
      const files = await db.all<FileRow>('SELECT * FROM files WHERE record = ?', id);
      if (complete && files.every((file) => file.state === 'arrived')) {
        await db.run('DELETE FROM records WHERE id = ?', id);
        await db.run(
          'UPDATE forms SET cleared = cleared + 1, refusals = refusals + ? WHERE seat = ? AND id = ?',
          ...[record.refused, record.seat, record.form],
        );
        return drop(db, 'record = ?', id);
      }
      const same = (one: Said['media'][number], file: FileRow) =>
        one.question_key === file.question && one.sha256 === file.sha256;
      const named = (file: FileRow) => media.some((one) => same(one, file));
      const gone = media.some(
        (one) =>
          ['needed', 'refused'].includes(one.state) && !files.some((file) => same(one, file)),
      );
      const reason = files.some((file) => file.state === 'refused')
        ? 'file_refused'
        : files.some((file) => file.state === 'stuck')
          ? 'file_stuck'
          : gone
            ? 'file_gone'
            : complete && every && !files.every(named)
              ? 'files_not_asked'
              : // What is said about one file does not settle what was wrong with the others.
                every
                ? null
                : record.reason;
      await db.run('UPDATE records SET at_base = 1, reason = ? WHERE id = ?', reason, id);
      return [];
    });
  }

  /** Only after a clear warning, and only what needs attention. */
  discardRecord(id: string): Promise<string[]> {
    return this.save(async (db) => {
      const [there] = await db.all('SELECT 1 FROM records WHERE id = ? AND reason > ?', id, '');
      if (!there) throw new NotAllowed('not_refused');
      await db.run('DELETE FROM records WHERE id = ?', id);
      return drop(db, 'record = ?', id);
    });
  }

  // The rest

  async fileNames(): Promise<Set<string>> {
    const rows = await this.read<{ name: string }>('SELECT name FROM files');
    return new Set(rows.map((row) => row.name));
  }

  async note(name: string): Promise<string | undefined> {
    const [row] = await this.read<{ value: string }>(
      'SELECT value FROM notes WHERE name = ?',
      name,
    );
    return row?.value;
  }

  setNote(name: string, value: string): Promise<void> {
    return this.save((db) =>
      db.run('INSERT OR REPLACE INTO notes (name, value) VALUES (?, ?)', name, value),
    );
  }
}

/** Forgets these files. Whoever asked then removes the sealed ones, or the next start does. */
async function drop(db: Database, which: string, ...values: Value[]): Promise<string[]> {
  const rows = await db.all<{ name: string }>(
    `DELETE FROM files WHERE ${which} RETURNING name`,
    ...values,
  );
  return rows.map((row) => row.name);
}
