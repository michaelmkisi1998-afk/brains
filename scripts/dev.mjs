// Starts everything on this PC. Press Ctrl+C to stop the web app, API and worker.
import { spawn, spawnSync } from 'node:child_process';
import { randomUUID } from 'node:crypto';
import { connect } from 'node:net';
import { join } from 'node:path';
import { makeEnv } from './env.mjs';
import { python, root, run } from './run.mjs';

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
    'Postgres, Redis, files and test inbox',
    'docker',
    // The worker used to be a container. An old one would take jobs that it cannot do.
    ['compose', 'up', '-d', '--wait', '--remove-orphans'],
  ],
  [
    'sandbox',
    'docker',
    [
      ...['build', '--tag', 'brains-sandbox:dev'],
      ...['--file', join(root, 'api', 'sandbox', 'Dockerfile'), join(root, 'api')],
    ],
  ],
  ['database update', 'uv', ['run', 'alembic', 'upgrade', 'head'], api],
  ['university rules', 'uv', ['run', 'python', '-m', 'modules.rule_pack.loader'], api],
  ['bucket', 'uv', ['run', 'python', '-m', 'core.store'], api],
]) {
  console.log(`Starting: ${name}`);
  const { code, output } = await run(name, command, args, options);
  if (code !== 0) {
    console.error(output);
    process.exit(1);
  }
}

const programs = [];
let stopping = false;
const stop = (code = 0) => {
  if (stopping) return;
  stopping = true;
  for (const p of programs) {
    // On Windows, kill() leaves behind the programs that this one started.
    if (process.platform === 'win32')
      spawnSync('taskkill', ['/PID', String(p.pid), '/T', '/F'], { windowsHide: true });
    else p.kill();
  }
  process.exit(code);
};
const start = (name, command, args, cwd) => {
  const p = spawn(command, args, { cwd, stdio: 'inherit', windowsHide: true });
  programs.push(p);
  p.on('error', () => stop(1));
  p.on('exit', () => {
    if (stopping) return;
    console.error(`The ${name} stopped, so everything else was stopped too.`);
    stop(1);
  });
  return p;
};
// A job that is cut off is safe: the hourly sweep gives it to the next worker.
for (const signal of ['SIGINT', 'SIGTERM', 'SIGHUP']) process.on(signal, () => stop());

// One for each queue, so that an email never waits behind a virus scan.
const celery = ['-m', 'celery', '-A', 'worker'];
for (const queue of ['quick', 'slow']) {
  // Its own name, so that no other worker can answer for it.
  const worker = `brains-${queue}@${randomUUID()}`;
  console.log(`Starting: ${queue} worker`);
  start(
    `${queue} worker`,
    python,
    // Celery's other pools do not work on Windows. This one does one job at a time.
    [...celery, 'worker', '-P', 'solo', '-Q', queue, '-l', 'WARNING', '-n', worker],
    api.cwd,
  );
  const end = Date.now() + 60_000;
  while (
    (await run('ping', python, [...celery, 'inspect', 'ping', '-d', worker], api)).code !== 0
  ) {
    if (Date.now() > end) {
      console.error('A worker does not answer, so no job would ever finish. BRAINS was stopped.');
      stop(1);
    }
  }
}
start(
  'API',
  'uv',
  [
    ...['run', 'uvicorn', 'main:app', '--port', '8010', '--reload', '--no-access-log'],
    ...['--timeout-keep-alive', '75'],
  ],
  api.cwd,
);
const next = join(root, 'node_modules', 'next', 'dist', 'bin', 'next');
start(
  'web app',
  process.execPath,
  [next, 'dev', '--hostname', 'localhost', '--port', '3000'],
  join(root, 'web'),
);
console.log('\nBRAINS:      http://localhost:3000\nTest inbox:  http://localhost:58025\n');
// In the background, because the first one is large. Uploads wait until it is there.
run('virus list', process.execPath, ['scripts/virus-list.mjs']).then(({ code }) => {
  if (code !== 0 && !stopping) {
    console.error('The virus list was not refreshed. Try: npm run virus-list');
  }
});
