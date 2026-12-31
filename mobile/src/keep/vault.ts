import { clean, type MediaType } from './clean';
import type { Phone } from './ports';
import { type NewFile, Store } from './store';

/** Why the app may not go on. Nothing is deleted then. */
export type StopReason = 'no_cipher' | 'key_gone' | 'database_gone' | 'cannot_open' | 'safe_shut';
export class Stopped extends Error {
  constructor(readonly reason: StopReason) {
    super(reason);
  }
}

export class FileTooLarge extends Error {}
export class Unreadable extends Error {}

const KEYS = ['key.database', 'key.files'] as const;
/** In the safe once the database was made, so that an empty phone is not taken for a new one. */
const MADE = 'database.made';

/** The database and the sealed files, with the keys that open them. */
export class Vault {
  private constructor(
    private readonly phone: Phone,
    readonly store: Store,
    private readonly fileKey: string,
  ) {}

  /** Refuses to collect if anything about the encryption is not as it should be. */
  static async open(phone: Phone): Promise<Vault> {
    const { disk } = phone;
    await disk.clearPlain();
    const [hasDatabase, sealed] = [await disk.hasDatabase(), await disk.sealed()];
    const made = !!(await safely(() => phone.safe.get(MADE)));
    const used = made || sealed.length > 0;
    // Making a new one would hide that records are gone.
    if (!hasDatabase && used) throw new Stopped('database_gone');
    const [databaseKey, fileKey] = await safely(() => keys(phone, hasDatabase));
    const db = await disk.openDatabase();
    // Without SQLCipher the key is silently ignored, and everything would lie open.
    const [cipher] = await db.all<{ cipher_version?: string }>('PRAGMA cipher_version');
    if (!cipher?.cipher_version) throw new Stopped('no_cipher');
    let store: Store;
    try {
      await db.exec(`PRAGMA key = "x'${databaseKey}'"`);
      await db.all('SELECT count(*) FROM sqlite_master');
      const [found] = await db.all<{ user_version: number }>('PRAGMA user_version');
      if (!found?.user_version && used) throw new Stopped('database_gone');
      store = await Store.open(db);
    } catch (error) {
      throw error instanceof Stopped ? error : new Stopped('cannot_open');
    }
    if (!made) await safely(() => put(phone, MADE, '1'));
    const vault = new Vault(phone, store, fileKey);
    const known = await store.fileNames();
    await vault.remove(sealed.filter((name) => !known.has(name)));
    return vault;
  }

  /**
   * Cleans a photo, a sound or a file, seals it and writes it. It counts only once the store knows
   * it. Until then the next start clears it away.
   */
  async seal(question: string, plain: Uint8Array, most: number): Promise<NewFile> {
    const { ciphers, disk } = this.phone;
    const { type, bytes } = clean(plain);
    if (bytes.length > most) throw new FileTooLarge();
    const [name, sha256] = [ciphers.id(), await ciphers.sha256(bytes)];
    await disk.write(name, await ciphers.seal(this.fileKey, bytes, name));
    return { name, question, sha256, type, bytes: bytes.length };
  }

  /** The very bytes that were sealed, or an error. */
  async unseal({ name, sha256 }: { name: string; sha256: string }): Promise<Uint8Array> {
    const { ciphers, disk } = this.phone;
    try {
      const bytes = await ciphers.unseal(this.fileKey, await disk.read(name), name);
      if ((await ciphers.sha256(bytes)) === sha256) return bytes;
    } catch {
      // The same to whoever asked: this file cannot be sent.
    }
    throw new Unreadable();
  }

  async remove(names: string[]): Promise<void> {
    for (const name of names) await this.phone.disk.remove(name);
  }
}

/** A safe that does not answer is a reason to stop. */
async function safely<T>(work: () => Promise<T>): Promise<T> {
  try {
    return await work();
  } catch (error) {
    throw error instanceof Stopped ? error : new Stopped('safe_shut');
  }
}

async function put({ safe }: Phone, name: string, value: string): Promise<void> {
  await safe.set(name, value);
  if ((await safe.get(name)) !== value) throw new Stopped('safe_shut');
}

async function keys(phone: Phone, inUse: boolean): Promise<[string, string]> {
  const found: string[] = [];
  for (const name of KEYS) {
    let key = await phone.safe.get(name);
    if (!key && inUse) throw new Stopped('key_gone');
    if (!key) {
      key = phone.ciphers.random(32);
      await put(phone, name, key);
    }
    found.push(key);
  }
  return found as [string, string];
}

export type { MediaType };
