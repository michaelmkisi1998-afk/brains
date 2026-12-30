import { existsSync } from 'node:fs';
import { join } from 'node:path';
import { root, run, together } from './run.mjs';

const full = process.argv[2] === 'full';
const api = { cwd: join(root, 'api') };
const node = process.execPath;
const bin = (name) => join(root, 'node_modules', ...name.split('/'));

const quick = [
  run('python format', 'uv', ['run', 'ruff', 'format', '--check', '.'], api),
  run('python lint', 'uv', ['run', 'ruff', 'check', '.'], api),
  run('python types', 'uv', ['run', 'pyright'], api),
  run('python tests', 'uv', ['run', 'pytest', '-m', 'not sandbox and not database'], api),
  run(
    'starts with only the live packages',
    'uv',
    ['run', '--isolated', '--no-dev', '--locked', 'python', 'live_start.py'],
    api,
  ),
  run('api client is current', node, ['scripts/api-client.mjs', '--check']),
];
if (existsSync(join(root, 'web', 'package.json'))) {
  const web = { cwd: join(root, 'web') };
  quick.push(
    run('web format and lint', node, [bin('@biomejs/biome/bin/biome'), 'check', '.']),
    run('web page types', node, [bin('next/dist/bin/next'), 'typegen'], web).then((made) =>
      made.code ? made : run('web types', node, [bin('typescript/bin/tsc'), '--noEmit'], web),
    ),
    run('web tests', node, [bin('vitest/vitest.mjs'), 'run'], web),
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
    run('web packages with known faults', node, [process.env.npm_execpath, 'audit', '--omit=dev']),
  ]);
  // On its own: it starts a Postgres and dumps a whole database.
  ok = (await together([run('backup and restore', node, ['scripts/backup-proof.mjs'])])) && ok;
  // On its own: it builds the site and opens three browsers.
  ok = (await together([run('browser tests', node, ['scripts/e2e.mjs'])])) && ok;
}
process.exit(ok ? 0 : 1);
