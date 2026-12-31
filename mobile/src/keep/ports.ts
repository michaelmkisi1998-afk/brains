/**
 * What the app needs from a phone. Everything that must never fail is written against these, so
 * that it runs in Node too and can be stopped there at every step.
 */

export type Value = string | number | null;

/** One connection. Only Store may use it, one piece of work at a time. */
export interface Database {
  exec(sql: string): Promise<void>;
  run(sql: string, ...values: Value[]): Promise<void>;
  all<T>(sql: string, ...values: Value[]): Promise<T[]>;
}

export interface Disk {
  hasDatabase(): Promise<boolean>;
  openDatabase(): Promise<Database>;
  /** The sealed files, by name. */
  sealed(): Promise<string[]>;
  write(name: string, bytes: Uint8Array): Promise<void>;
  read(name: string): Promise<Uint8Array>;
  /** Safe to repeat. */
  remove(name: string): Promise<void>;
  /** Clears every place where the camera, the recorder or Android leaves a plain copy. */
  clearPlain(): Promise<void>;
}

/** Small secrets, in the phone's own safe. */
export interface Safe {
  get(name: string): Promise<string | null>;
  set(name: string, value: string): Promise<void>;
  remove(name: string): Promise<void>;
}

export interface Ciphers {
  /** In hexadecimal. */
  random(bytes: number): string;
  id(): string;
  sha256(bytes: Uint8Array): Promise<string>;
  /** AES-GCM. `name` is tied to the result, so that one file cannot stand in for another. */
  seal(key: string, bytes: Uint8Array, name: string): Promise<Uint8Array>;
  unseal(key: string, bytes: Uint8Array, name: string): Promise<Uint8Array>;
}

export type Reply = {
  status: number;
  /** Seconds, from Retry-After. */
  wait: number | null;
  /** What the server's clock said. */
  date: string | null;
  /** Undefined if it was not JSON. */
  body: unknown;
};

/** Both throw if there is no connection, or if it was lost before the answer. */
export interface Network {
  ask(method: 'GET' | 'POST', path: string, token?: string, body?: string): Promise<Reply>;
  /** Sends a file to the store, and gives the status. */
  put(url: string, bytes: Uint8Array): Promise<number>;
}

export type Phone = {
  disk: Disk;
  safe: Safe;
  ciphers: Ciphers;
  network: Network;
  now: () => Date;
  version: string;
};
