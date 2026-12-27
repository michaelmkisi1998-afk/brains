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
];
if (existsSync(join(root, 'web', 'package.json'))) {
  const web = { cwd: join(root, 'web') };
  quick.push(
    run('web format and lint', node, [bin('@biomejs/biome/bin/biome'), 'check', '.']),
    run('web types', node, [bin('typescript/bin/tsc'), '--noEmit'], web),
    run('web tests', node, [bin('vitest/vitest.mjs'), 'run'], web),
  );
}
let ok = await together(quick);

if (full && ok) {
  // One after another: they share Docker, the database and this computer's memory.
  ok = await together([run('sandbox tests', 'uv', ['run', 'pytest', '-m', 'sandbox'], api)]);
  ok = (await together([run('database tests', 'uv', ['run', 'pytest', '-m', 'database'], api)])) && ok;
}
process.exit(ok ? 0 : 1);
