/**
 * A phone made of Node: a real SQLite file, real files and real AES-GCM. It can be stopped at any
 * step, before or just after the step was done. A stopped program does nothing more, not even its
 * own cleaning up, so what is left on the disk is what the next start finds.
 */
import { createHash, randomBytes, randomUUID, webcrypto } from 'node:crypto';
import {
  existsSync,
  mkdirSync,
  mkdtempSync,
  readdirSync,
  readFileSync,
  rmSync,
  writeFileSync,
} from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { DatabaseSync, type SQLInputValue } from 'node:sqlite';
import type { Network, Phone } from './ports';

/** What lives on after the program stops. */
export class Handset {
  readonly dir = mkdtempSync(join(tmpdir(), 'brains-phone-'));
  readonly safe = new Map<string, string>();
  readonly sealed = join(this.dir, 'sealed');
  readonly plain = join(this.dir, 'plain');

  constructor() {
    mkdirSync(this.sealed);
    mkdirSync(this.plain);
  }

  files = () => ({ sealed: readdirSync(this.sealed), plain: readdirSync(this.plain) });
  throwAway = () => rmSync(this.dir, { recursive: true, force: true });
}

export type Stop = { at: number; after: boolean };
const never = () => new Promise<never>(() => {});

/** One run of the program on that handset. */
export class Program {
  steps = 0;
  /** Resolves when the program was stopped. */
  readonly stopped: Promise<'stopped'>;
  private dead = false;
  private stop: () => void = () => {};
  private db?: DatabaseSync;
  readonly phone: Phone;

  constructor(
    readonly handset: Handset,
    base: Network,
    private readonly when?: Stop,
    readonly now: () => Date = () => new Date(),
    cipher = 'made for tests',
  ) {
    this.stopped = new Promise((done) => {
      this.stop = () => {
        this.dead = true;
        this.db?.close(); // As when Android ends it: what was not committed is gone.
        done('stopped');
      };
    });
    const step = this.step.bind(this);
    const { safe, sealed, plain, dir } = handset;
    const file = join(dir, 'brains.db');
    this.phone = {
      now,
      version: '1.0.0',
      safe: {
        get: (name) => step(() => safe.get(name) ?? null),
        set: (name, value) => step(() => void safe.set(name, value)),
        remove: (name) => step(() => void safe.delete(name)),
      },
      disk: {
        hasDatabase: () => step(() => existsSync(file)),
        openDatabase: () =>
          step(() => {
            this.db ??= new DatabaseSync(file); // One connection for each program, as on Android.
            const { db } = this;
            return {
              // Stopping a program loses nothing that Windows or Linux still holds, so no waiting here.
              exec: (sql) =>
                step(() => db.exec(sql.replace('synchronous = FULL', 'synchronous = OFF'))),
              run: (sql, ...v) => step(() => void db.prepare(sql).run(...(v as SQLInputValue[]))),
              all: <T>(sql: string, ...v: SQLInputValue[]) =>
                step(() =>
                  sql === 'PRAGMA cipher_version' && cipher
                    ? ([{ cipher_version: cipher }] as T[])
                    : (db.prepare(sql).all(...v) as T[]),
                ),
            };
          }),
        sealed: () => step(() => readdirSync(sealed)),
        write: (name, bytes) =>
          // Half a file first, as when it is stopped in the middle.
          step(() => writeFileSync(join(sealed, name), bytes.slice(0, bytes.length / 2))).then(() =>
            step(() => writeFileSync(join(sealed, name), bytes)),
          ),
        read: (name) => step(() => new Uint8Array(readFileSync(join(sealed, name)))),
        remove: (name) => step(() => rmSync(join(sealed, name), { force: true })),
        clearPlain: () =>
          step(() => {
            for (const name of readdirSync(plain)) rmSync(join(plain, name));
          }),
      },
      ciphers: ciphersForTests,
      network: {
        ask: (...about) => step(() => base.ask(...about)),
        put: (...about) => step(() => base.put(...about)),
      },
    };
  }

  /** The work, or "stopped". */
  run<T>(work: Promise<T>): Promise<T | 'stopped'> {
    return Promise.race([work, this.stopped]);
  }

  async step<T>(work: () => T | Promise<T>): Promise<T> {
    if (this.dead) return never();
    this.steps += 1;
    const now = this.when?.at === this.steps;
    if (now && !this.when?.after) {
      this.stop();
      return never();
    }
    const done = await work();
    if (now) this.stop();
    return this.dead ? never() : done;
  }

  close() {
    if (!this.dead) this.stop();
  }
}

const key = (hex: string) =>
  webcrypto.subtle.importKey('raw', Buffer.from(hex, 'hex'), 'AES-GCM', false, [
    'encrypt',
    'decrypt',
  ]);
const how = (iv: Uint8Array, name: string) => ({
  ...{ name: 'AES-GCM', iv: new Uint8Array(iv) },
  additionalData: new TextEncoder().encode(name),
});
export const ciphersForTests: Phone['ciphers'] = {
  random: (bytes) => randomBytes(bytes).toString('hex'),
  id: () => randomUUID(),
  sha256: async (bytes) => createHash('sha256').update(bytes).digest('hex'),
  seal: async (hex, bytes, name) => {
    const iv = randomBytes(12);
    const plain = new Uint8Array(bytes);
    const done = await webcrypto.subtle.encrypt(how(iv, name), await key(hex), plain);
    return new Uint8Array(Buffer.concat([iv, Buffer.from(done)]));
  },
  unseal: async (hex, bytes, name) => {
    const text = new Uint8Array(bytes.slice(12));
    const about = how(bytes.slice(0, 12), name);
    return new Uint8Array(await webcrypto.subtle.decrypt(about, await key(hex), text));
  },
};
