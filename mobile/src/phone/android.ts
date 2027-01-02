/** The phone itself, behind the interfaces of keep/ports.ts. Nothing here writes to a log. */

import { fetch } from 'expo/fetch';
import {
  AESEncryptionKey,
  AESSealedData,
  aesDecryptAsync,
  aesEncryptAsync,
  CryptoDigestAlgorithm,
  digest,
  getRandomValues,
  randomUUID,
} from 'expo-crypto';
import { Directory, File, Paths } from 'expo-file-system';
import * as SecureStore from 'expo-secure-store';
import { defaultDatabaseDirectory, openDatabaseAsync, type SQLiteDatabase } from 'expo-sqlite';
import { ADDRESS, mayAsk, VERSION } from '../address';
import type { Ciphers, Disk, Network, Phone } from '../keep/ports';

const DATABASE = 'brains.db';
const ANSWER_WITHIN = 60_000;
/** The first and smallest question of every sync. Without a connection, nobody should wait long. */
const HELLO_WITHIN = 20_000;
/** A large file on a slow network. */
const FILE_WITHIN = 15 * 60_000;

const sealedFolder = () => {
  const folder = new Directory(Paths.document, 'sealed');
  folder.create({ intermediates: true, idempotent: true });
  return folder;
};

let open: SQLiteDatabase | undefined;
const disk: Disk = {
  hasDatabase: async () => new File(`file://${defaultDatabaseDirectory}/${DATABASE}`).exists,
  openDatabase: async () => {
    open ??= await openDatabaseAsync(DATABASE);
    const db = open;
    return {
      exec: (sql) => db.execAsync(sql),
      run: async (sql, ...values) => void (await db.runAsync(sql, values)),
      all: (sql, ...values) => db.getAllAsync(sql, values),
    };
  },
  sealed: async () =>
    sealedFolder()
      .list()
      .map((one) => one.name),
  write: async (name, bytes) => {
    const file = new File(sealedFolder(), name);
    await file.write(bytes);
    if (file.size !== bytes.length) throw new Error('The file was not written in full');
  },
  read: (name) => new File(sealedFolder(), name).bytes(),
  remove: async (name) => {
    const file = new File(sealedFolder(), name);
    if (file.exists) file.delete();
  },
  // The camera, the recorder and the file picker all leave their copies in here.
  clearPlain: async () => {
    for (const one of Paths.cache.list()) one.delete();
  },
};

const safe = {
  // Never with requireAuthentication: a new fingerprint would make the keys unreadable.
  get: (name: string) => SecureStore.getItemAsync(name),
  set: (name: string, value: string) => SecureStore.setItemAsync(name, value),
  remove: (name: string) => SecureStore.deleteItemAsync(name),
};

const hex = (bytes: Uint8Array) =>
  Array.from(bytes, (one) => one.toString(16).padStart(2, '0')).join('');
const about = (name: string) => ({ additionalData: new TextEncoder().encode(name) });
const ciphers: Ciphers = {
  random: (bytes) => hex(getRandomValues(new Uint8Array(bytes))),
  id: () => randomUUID(),
  sha256: async (bytes) =>
    hex(new Uint8Array(await digest(CryptoDigestAlgorithm.SHA256, new Uint8Array(bytes)))),
  seal: async (key, bytes, name) => {
    const sealed = await aesEncryptAsync(
      bytes,
      await AESEncryptionKey.import(key, 'hex'),
      about(name),
    );
    return sealed.combined();
  },
  unseal: async (key, bytes, name) =>
    aesDecryptAsync(AESSealedData.fromCombined(bytes), await AESEncryptionKey.import(key, 'hex'), {
      ...about(name),
      output: 'bytes',
    }),
};

async function send(url: string, within: number, init: Parameters<typeof fetch>[1]) {
  if (!mayAsk(url)) throw new Error('Only HTTPS is allowed');
  const stop = new AbortController();
  const timer = setTimeout(() => stop.abort(), within);
  try {
    const answer = await fetch(url, {
      ...init,
      ...{ credentials: 'omit', redirect: 'error', signal: stop.signal },
    });
    return { answer, text: await answer.text() };
  } finally {
    clearTimeout(timer);
  }
}

const network: Network = {
  ask: async (method, path, token, body) => {
    const within = path === '/me' ? HELLO_WITHIN : ANSWER_WITHIN;
    const { answer, text } = await send(`${ADDRESS}/api/v1/sync${path}`, within, {
      method,
      headers: {
        ...(token ? { Authorization: `Bearer ${token}` } : {}),
        ...(body === undefined ? {} : { 'Content-Type': 'application/json' }),
      },
      body,
    });
    const wait = Number.parseInt(answer.headers.get('retry-after') ?? '', 10);
    let found: unknown;
    try {
      found = JSON.parse(text);
    } catch {
      found = undefined;
    }
    return {
      status: answer.status,
      wait: Number.isNaN(wait) ? null : wait,
      date: answer.headers.get('date'),
      body: found,
    };
  },
  put: async (url, bytes) => {
    const body = new Uint8Array(bytes);
    return (await send(url, FILE_WITHIN, { method: 'PUT', body })).answer.status;
  },
};

export const android: Phone = {
  ...{ disk, safe, ciphers, network },
  now: () => new Date(),
  version: VERSION,
};

/** The bytes of a plain copy that the camera or the recorder made, which is then deleted. */
export async function takePlain<T>(uri: string, use: (bytes: Uint8Array) => Promise<T>) {
  const file = new File(uri);
  try {
    return await use(await file.bytes());
  } finally {
    if (file.exists) file.delete();
  }
}
