// Starts everything on this PC. Press Ctrl+C to stop the web app and API.
import { spawn, spawnSync } from 'node:child_process';
import { connect } from 'node:net';
import { join } from 'node:path';
import { makeEnv } from './env.mjs';
import { root, run } from './run.mjs';

// Windows lets two programs share a port, and then an old copy may answer instead of this one.
for (const [port, name] of [
  [3000, 'web app'],
  [8010, 'API'],
]) {
  const busy = await new Promise((resolve) => {
    const socket = connect(port, 'localhost', () => resolve(true));
    socket.on('error', () => resolve(false));
    socket.on('connect', () => socket.destroy());
  });
  if (busy) {
    console.error(
      `Port ${port} is in use, so the ${name} cannot start. Is BRAINS already running?`,
    );
    process.exit(1);
  }
}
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
  for (const p of programs) {
    // On Windows, kill() leaves behind the programs that this one started.
    if (process.platform === 'win32') spawnSync('taskkill', ['/PID', String(p.pid), '/T', '/F']);
    else p.kill();
  }
  process.exit();
};
process.on('SIGINT', stop);
for (const p of programs) p.on('exit', stop);
