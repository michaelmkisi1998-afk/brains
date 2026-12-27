// Starts everything on this PC. Press Ctrl+C to stop the web app and API.
import { spawn } from 'node:child_process';
import { join } from 'node:path';
import { makeEnv } from './env.mjs';
import { root, run } from './run.mjs';

makeEnv();
await run('hooks', process.execPath, ['scripts/hooks.mjs']);
const api = { cwd: join(root, 'api') };
for (const [name, command, args, options] of [
  ['libraries', 'uv', ['sync', '--quiet'], api],
  [
    'Postgres, Redis, worker, files and test inbox',
    'docker',
    ['compose', 'up', '-d', '--build', '--wait'],
  ],
  ['database update', 'uv', ['run', 'alembic', 'upgrade', 'head'], api],
]) {
  console.log(`Starting: ${name}`);
  const { code, output } = await run(name, command, args, options);
  if (code !== 0) {
    console.error(output);
    process.exit(1);
  }
}
const next = join(root, 'node_modules', 'next', 'dist', 'bin', 'next');
const programs = [
  spawn('uv', ['run', 'uvicorn', 'main:app', '--port', '8010', '--reload', '--no-access-log'], {
    ...api,
    stdio: 'inherit',
  }),
  spawn(process.execPath, [next, 'dev', '--hostname', 'localhost', '--port', '3000'], {
    cwd: join(root, 'web'),
    stdio: 'inherit',
  }),
];
console.log('\nBRAINS:      http://localhost:3000\nTest inbox:  http://localhost:58025\n');
const stop = () => {
  for (const p of programs) p.kill();
  process.exit();
};
process.on('SIGINT', stop);
for (const p of programs) p.on('exit', stop);
