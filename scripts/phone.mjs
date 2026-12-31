// The phone app against a real base.
//   node scripts/phone.mjs            the app's storage and sync in Node, stopped many times
//   node scripts/phone.mjs emulator   the built app on an Android emulator that is running
import { createHash } from 'node:crypto';
import { get } from 'node:http';
import { join } from 'node:path';
import { startPhoneBase } from './phone-base.mjs';
import { runOnEmulator } from './phone-emulator.mjs';
import { root, run } from './run.mjs';

/** The link is signed for the name of the store that the phone uses. */
const download = (url) =>
  new Promise((done, fail) => {
    const { host, pathname, search } = new URL(url);
    const at = { host: '127.0.0.1', port: 57070, path: pathname + search, headers: { host } };
    get(at, async (answer) => {
      const bytes = Buffer.concat(await answer.toArray());
      if (answer.statusCode === 200) done(bytes);
      else fail(new Error(`The photo cannot be opened: ${answer.statusCode}`));
    }).on('error', fail);
  });

const emulator = process.argv[2] === 'emulator';
const base = await startPhoneBase(emulator ? '10.0.2.2' : '127.0.0.1');
let code = 1;
try {
  if (emulator) await runOnEmulator(base);
  else {
    const mobile = join(root, 'mobile');
    const vitest = join(root, 'node_modules', 'vitest', 'vitest.mjs');
    const env = { BRAINS_PHONE_BASE: JSON.stringify({ address: base.address, code: base.code }) };
    const done = await run('phone', process.execPath, [vitest, 'run'], { cwd: mobile, env });
    console.log(done.output);
    if (done.code !== 0) throw new Error('The phone did not bring everything to the base');
  }
  await look(base, emulator ? 1 : 2);
  code = 0;
} catch (error) {
  console.error(error);
} finally {
  await base.stop();
}
process.exit(code);

/** What the researcher sees: each record once, with its answers, and photos that can be opened. */
async function look({ ask, project }, photos) {
  const { items } = await ask('GET', `${project}/records`);
  const said = items.map((one) => [one.consent, one.state, one.copy_of, one.faults]);
  const right = [
    [false, 'new', null, 0],
    [true, 'new', null, 0],
  ];
  if (JSON.stringify(said.sort()) !== JSON.stringify(right))
    throw new Error(`The base has other records: ${JSON.stringify(said)}`);
  const yes = await ask('GET', `${project}/records/${items.find((one) => one.consent).id}`);
  if (yes.answers.village !== 'Bahi') throw new Error('The answer is not the one that was given');
  const named = [yes.answers.picture, ...(yes.answers.people ?? []).map((one) => one.face)];
  const wanted = named.filter(Boolean).sort();
  const found = [];
  for (const { id, state } of yes.media) {
    if (state !== 'arrived') throw new Error(`A photo is ${state}`);
    const { url } = await ask('GET', `${project}/records/${yes.id}/media/${id}/download`);
    const bytes = await download(url);
    found.push(createHash('sha256').update(bytes).digest('hex'));
    if (/Exif|GPS/.test(bytes.toString('latin1'))) throw new Error('A photo still has its notes');
  }
  if (found.length !== photos || JSON.stringify(found.sort()) !== JSON.stringify(wanted))
    throw new Error(`The photos are not the ones that were taken: ${found}`);
  console.log(`pass  the base has 2 records and ${photos} photos, each once`);
}
