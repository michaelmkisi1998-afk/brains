import { existsSync } from 'node:fs';
import { freemem } from 'node:os';
import { join } from 'node:path';
import { root, run, together } from './run.mjs';

const full = process.argv[2] === 'full';
const api = { cwd: join(root, 'api') };
const node = process.execPath;
const bin = (name) => join(root, 'node_modules', ...name.split('/'));

/** All at once can use up the memory of a small PC. Then two run at a time, and none is left out. */
let places = freemem() > 6 * 2 ** 30 ? 99 : 2;
const waiting = [];
async function turn(...step) {
  if (places > 0) places -= 1;
  else await new Promise((go) => waiting.push(go));
  const done = await run(...step);
  if (waiting.length) waiting.shift()();
  else places += 1;
  return done;
}

const quick = [
  turn('python format', 'uv', ['run', 'ruff', 'format', '--check', '.'], api),
  turn('python lint', 'uv', ['run', 'ruff', 'check', '.'], api),
  turn('python types', 'uv', ['run', 'pyright'], api),
  turn('python tests', 'uv', ['run', 'pytest', '-m', 'not sandbox and not database'], api),
  turn(
    'starts with only the live packages',
    'uv',
    ['run', '--isolated', '--no-dev', '--locked', 'python', 'live_start.py'],
    api,
  ),
  turn('api client is current', node, ['scripts/api-client.mjs', '--check']),
];
if (existsSync(join(root, 'web', 'package.json'))) {
  const web = { cwd: join(root, 'web') };
  quick.push(
    turn('web and phone format and lint', node, [bin('@biomejs/biome/bin/biome'), 'check', '.']),
    turn('web page types', node, [bin('next/dist/bin/next'), 'typegen'], web).then((made) =>
      made.code ? made : turn('web types', node, [bin('typescript/bin/tsc'), '--noEmit'], web),
    ),
    turn('web tests', node, [bin('vitest/vitest.mjs'), 'run'], web),
  );
}
if (existsSync(join(root, 'mobile', 'package.json'))) {
  const mobile = { cwd: join(root, 'mobile') };
  quick.push(
    turn('phone types', node, [bin('typescript/bin/tsc'), '--noEmit'], mobile),
    turn('phone tests', node, [bin('vitest/vitest.mjs'), 'run'], mobile),
  );
}
let ok = await together(quick);

if (full && ok) {
  // A virus scan needs about 1 GB, so tests in one group never run side by side.
  const pytest = (kind) => ['run', 'pytest', '-n', '3', '--dist', 'loadgroup', '-m', kind];
  ok = await together([
    run('sandbox tests', 'uv', pytest('sandbox'), api),
    run('database tests', 'uv', pytest('database'), api),
    run('python packages with known faults', 'uv', ['audit', '--locked', '--no-dev'], api),
    run('web and phone packages with known faults', node, [
      process.env.npm_execpath,
      'audit',
      '--omit=dev',
    ]),
  ]);
  // On its own: it starts a Postgres and dumps a whole database.
  ok = (await together([run('backup and restore', node, ['scripts/backup-proof.mjs'])])) && ok;
  // On its own: it builds the site and opens three browsers.
  ok = (await together([run('browser tests', node, ['scripts/e2e.mjs'])])) && ok;
  // On its own: it starts the API and its workers.
  ok = (await together([run('phone against the real base', node, ['scripts/phone.mjs'])])) && ok;
}
process.exit(ok ? 0 : 1);
