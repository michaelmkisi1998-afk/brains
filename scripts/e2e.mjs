// Browser tests on the built site, with their own database, queue and ports.
// Add --built to use the last build again. Other words go to Playwright.
import { spawn } from 'node:child_process';
import { randomBytes } from 'node:crypto';
import { mkdirSync, openSync } from 'node:fs';
import { join } from 'node:path';
import { startFakeClaude } from './fake-claude.mjs';
import { python, root, run } from './run.mjs';

const node = process.execPath;
const api = join(root, 'api');
const web = join(root, 'web');
const next = join(root, 'node_modules', 'next', 'dist', 'bin', 'next');
const built = process.argv.includes('--built');
const database = (role) => `postgresql+psycopg://${role}:local@127.0.0.1:55432/brains_browser_test`;
const env = {
  BRAINS_ENVIRONMENT: 'local',
  BRAINS_WEB_ADDRESS: 'http://localhost:3001',
  BRAINS_DATABASE_URL: database('brains_app'),
  BRAINS_MIGRATION_URL: database('brains_owner'),
  BRAINS_PRIVACY_URL: database('brains_privacy'),
  BRAINS_VIEW_URL: database('brains_viewer'),
  BRAINS_REDIS_URL: 'redis://127.0.0.1:56379/8',
  BRAINS_ENCRYPTION_KEY: randomBytes(32).toString('base64'),
  BRAINS_SCHEDULE_SECRET: randomBytes(32).toString('base64'),
  BRAINS_MAIL_URL: 'smtp://127.0.0.1:51025',
  BRAINS_MAIL_FROM: 'BRAINS <no-reply@brains.example>',
  BRAINS_ADDRESS_HEADER: 'none',
  BRAINS_FILES_URL: 'http://127.0.0.1:57070',
  BRAINS_FILES_PUBLIC_URL: '',
  BRAINS_FILES_BUCKET: 'brains-browser-test',
  BRAINS_FILES_KEY: 'local',
  BRAINS_FILES_SECRET: 'localsecret',
  BRAINS_API_URL: 'http://127.0.0.1:8011',
  // Never the real one: these tests cost nothing.
  BRAINS_AI_KEY: 'for-tests',
  ANTHROPIC_BASE_URL: 'http://127.0.0.1:8012',
};

async function must(name, command, args, cwd = root) {
  const { code, output } = await run(name, command, args, { cwd, env });
  if (code !== 0) {
    console.error(`${name} failed\n${output}`);
    process.exit(1);
  }
}
const sql = (text) => [
  ...['compose', 'exec', '-T', 'postgres', 'psql', '-U', 'brains_owner', '-d', 'postgres'],
  ...['-v', 'ON_ERROR_STOP=1', '-c', text],
];

await Promise.all([
  built || must('web build', node, [next, 'build'], web),
  (async () => {
    await must(
      'old test database',
      'docker',
      sql('DROP DATABASE IF EXISTS brains_browser_test WITH (FORCE)'),
    );
    await must('test database', 'docker', sql('CREATE DATABASE brains_browser_test'));
    await must('test queue', 'docker', [
      'compose',
      'exec',
      '-T',
      'redis',
      'redis-cli',
      '-n',
      '8',
      'flushdb',
    ]);
    await must('migrations', 'uv', ['run', 'alembic', 'upgrade', 'head'], api);
    await must('AI limits', 'docker', [
      ...['compose', 'exec', '-T', 'postgres', 'psql', '-U', 'brains_owner'],
      ...['-d', 'brains_browser_test', '-v', 'ON_ERROR_STOP=1', '-c'],
      `INSERT INTO ai_budgets (id, scope, monthly_limit_usd) VALUES
        (gen_random_uuid(), 'app', 500), (gen_random_uuid(), 'account', 50)`,
    ]);
    await must('university rules', 'uv', ['run', 'python', '-m', 'modules.rule_pack.loader'], api);
    await must('test bucket', 'uv', ['run', 'python', '-m', 'core.store'], api);
  })(),
]);

mkdirSync(join(root, 'tmp'), { recursive: true });
const log = openSync(join(root, 'tmp', 'browser-test-servers.log'), 'w');
const start = (command, args, cwd) =>
  spawn(command, args, {
    cwd,
    env: { ...process.env, ...env },
    stdio: ['ignore', log, log],
    windowsHide: true,
  });
const programs = [
  start(
    python,
    [
      ...['-m', 'uvicorn', 'browser_for_tests:site', '--port', '8011', '--no-access-log'],
      // Longer than the site keeps a connection, or it would ask on one that is just closing.
      ...['--log-level', 'warning', '--timeout-keep-alive', '75'],
    ],
    api,
  ),
  ...['quick', 'slow'].map((queue) =>
    start(
      python,
      [
        ...['-m', 'celery', '-A', 'browser_for_tests', 'worker', '-P', 'solo', '-l', 'ERROR'],
        ...['-Q', queue, '-n', `test-${queue}@%h`],
      ],
      api,
    ),
  ),
  start(node, [next, 'start', '--hostname', 'localhost', '--port', '3001'], web),
];
const claude = await startFakeClaude(8012);
// Every test joins from this one address, more often than BRAINS allows anyone in an hour. The
// limit stays as it is, and is tested in Python. Here it only starts again each minute.
const FORGET =
  "for _, k in ipairs(redis.call('keys', 'count:email:*')) do redis.call('del', k) end";
const again = setInterval(() => {
  const ask = ['exec', '-T', 'redis', 'redis-cli', '-n', '8', 'eval', FORGET, '0'];
  run('sign-up limit', 'docker', ['compose', ...ask], { env });
}, 60_000);
let code = 1;
try {
  const end = Date.now() + 120_000;
  for (const site of [env.BRAINS_API_URL, env.BRAINS_WEB_ADDRESS]) {
    while (
      !(await fetch(`${site}/api/health`).then(
        (r) => r.ok,
        () => false,
      ))
    ) {
      if (Date.now() > end)
        throw new Error('The test site did not start. See tmp/browser-test-servers.log');
      await new Promise((r) => setTimeout(r, 300));
    }
  }
  const playwright = join(root, 'node_modules', '@playwright', 'test', 'cli.js');
  const asked = process.argv.slice(2).filter((a) => a !== '--built');
  const tests = (...more) =>
    run('browser tests', node, [playwright, 'test', ...asked, '--pass-with-no-tests', ...more], {
      show: true,
      env,
    });
  // Those marked @alone change a switch for the whole app, so nothing may run beside them.
  const together = await tests('--grep-invert', '@alone');
  const one = ['--project', 'desktop', '--workers', '1', '--output', 'test-results/alone'];
  const alone = await tests('--grep', '@alone', ...one);
  code = together.code || alone.code;
} catch (error) {
  console.error(error);
} finally {
  clearInterval(again);
  for (const p of programs) p.kill();
  claude.close();
}
process.exit(code);
