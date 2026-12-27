import { join } from 'node:path';
import { root, run, together } from './run.mjs';

const api = { cwd: join(root, 'api') };
const lint = await together([
  run('python lint fixes', 'uv', ['run', 'ruff', 'check', '--fix', '.'], api),
]);
const format = await together([run('python format', 'uv', ['run', 'ruff', 'format', '.'], api)]);
const web = await together([
  run('web fixes', process.execPath, [
    join(root, 'node_modules/@biomejs/biome/bin/biome'),
    'check',
    '--write',
    '.',
  ]),
]);
process.exit(web && lint && format ? 0 : 1);
