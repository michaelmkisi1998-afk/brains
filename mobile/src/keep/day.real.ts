/**
 * The same working day against the real API, its workers and its virus check. The app is stopped
 * many times on the way, and the network fails before and after requests. Start it with
 * "npm run phone:real".
 */
import { beforeAll, expect, it } from 'vitest';
import { day, type Memory, takePhotos } from './day-for-tests';
import { Handset, Program } from './phone-for-tests';
import type { Network } from './ports';
import { Sync } from './sync';
import { Vault } from './vault';

const { address, code } = JSON.parse(process.env.BRAINS_PHONE_BASE as string);
beforeAll(takePhotos);

let asked = 0;
/** Every fifth request is lost: half of them before the server gets it, and half after. */
async function line<T>(send: () => Promise<T>): Promise<T> {
  asked += 1;
  if (asked % 10 === 5) throw new Error('No network');
  const done = await send();
  if (asked % 10 === 0) throw new Error('No network');
  return done;
}
const network: Network = {
  ask: (method, path, token, body) =>
    line(async () => {
      const answer = await fetch(`${address}/api/v1/sync${path}`, {
        ...{ method, body },
        headers: {
          ...(body ? { 'content-type': 'application/json' } : {}),
          ...(token ? { authorization: `Bearer ${token}` } : {}),
        },
      });
      const wait = answer.headers.get('retry-after');
      return {
        status: answer.status,
        wait: wait === null ? null : Number(wait),
        date: answer.headers.get('date'),
        body: await answer.json().catch(() => undefined),
      };
    }),
  put: (url, bytes) =>
    line(async () => (await fetch(url, { method: 'PUT', body: new Uint8Array(bytes) })).status),
};

it('brings everything to the real base once', async () => {
  const handset = new Handset();
  const memory: Memory = { yes: {}, no: {} };
  let stops = 0;
  // Always a few steps further than the day before, so that every part of the work is cut. Later
  // days are short, and end by themselves.
  for (let at = 3; at < 200; at += 7) {
    const program = new Program(handset, network, { at, after: at % 2 === 0 });
    if ((await program.run(day(program, memory, code))) === 'stopped') stops += 1;
    program.close();
  }
  expect(stops).toBeGreaterThan(10);
  const program = new Program(handset, network);
  const vault = await Vault.open(program.phone);
  const sync = new Sync(program.phone, vault);
  // Until the virus check of both photos is done.
  for (const end = Date.now() + 480_000; (await vault.store.records()).length; ) {
    expect(Date.now(), JSON.stringify(await vault.store.records())).toBeLessThan(end);
    await sync.run();
    await new Promise((go) => setTimeout(go, 1000));
  }
  const [form] = await vault.store.forms();
  expect([form?.done, form?.cleared]).toEqual([1, 2]);
  program.close();
  expect(handset.files()).toEqual({ sealed: [], plain: [] });
  handset.throwAway();
  console.log(`Stopped ${stops} times, with ${asked} requests.`);
}, 600_000);
