// The real API and its workers for the tests of the phone app, with a database, a queue, a bucket
// and a port of their own. A researcher signs up, publishes one form and adds an operator, all
// through the API. Needs the services of compose.yaml and the virus list.
import { spawn, spawnSync } from 'node:child_process';
import { randomBytes, randomUUID } from 'node:crypto';
import { mkdirSync, openSync } from 'node:fs';
import { join } from 'node:path';
import { HOUSE } from '../mobile/src/keep/base-for-tests.ts';
import { python, root, run } from './run.mjs';

const PORT = 8021;
const DATABASE = 'brains_phone_test';
const REDIS = '10'; // The Python tests empty 9, and the browser tests 8.
const PASSWORD = 'maji-safi-kijijini';
const INBOX = 'http://127.0.0.1:58025/api/v1';
const WEB = 'http://localhost:3999'; // Nothing runs there. Requests only have to name it.
const api = join(root, 'api');

const compose = (...args) => ['compose', 'exec', '-T', ...args];
const sql = (database, text) =>
  compose(
    'postgres',
    'psql',
    '-U',
    'brains_owner',
    '-d',
    database,
    '-v',
    'ON_ERROR_STOP=1',
    '-c',
    text,
  );

/** `seenFrom` is this computer as the phone sees it: 127.0.0.1, or 10.0.2.2 from an emulator. */
export async function startPhoneBase(seenFrom) {
  const as = (role) => `postgresql+psycopg://${role}:local@127.0.0.1:55432/${DATABASE}`;
  const env = {
    BRAINS_ENVIRONMENT: 'local',
    BRAINS_WEB_ADDRESS: WEB,
    BRAINS_DATABASE_URL: as('brains_app'),
    BRAINS_MIGRATION_URL: as('brains_owner'),
    BRAINS_PRIVACY_URL: as('brains_privacy'),
    BRAINS_VIEW_URL: as('brains_viewer'),
    BRAINS_REDIS_URL: `redis://127.0.0.1:56379/${REDIS}`,
    BRAINS_ENCRYPTION_KEY: randomBytes(32).toString('base64'),
    BRAINS_SCHEDULE_SECRET: randomBytes(32).toString('base64'),
    BRAINS_MAIL_URL: 'smtp://127.0.0.1:51025',
    BRAINS_MAIL_FROM: 'BRAINS <no-reply@brains.example>',
    BRAINS_ADDRESS_HEADER: 'none',
    BRAINS_FILES_URL: 'http://127.0.0.1:57070',
    BRAINS_FILES_PUBLIC_URL: `http://${seenFrom}:57070`,
    BRAINS_FILES_BUCKET: 'brains-phone-test',
    BRAINS_FILES_KEY: 'local',
    BRAINS_FILES_SECRET: 'localsecret',
    BRAINS_AI_KEY: '',
  };
  const must = async (name, command, args, cwd = root) => {
    const { code, output } = await run(name, command, args, { cwd, env });
    if (code !== 0) throw new Error(`${name} failed\n${output}`);
  };
  await must(
    'old database',
    'docker',
    sql('postgres', `DROP DATABASE IF EXISTS ${DATABASE} WITH (FORCE)`),
  );
  await must('database', 'docker', sql('postgres', `CREATE DATABASE ${DATABASE}`));
  await must('queue', 'docker', compose('redis', 'redis-cli', '-n', REDIS, 'flushdb'));
  await must('migrations', 'uv', ['run', 'alembic', 'upgrade', 'head'], api);
  await must('bucket', 'uv', ['run', 'python', '-m', 'core.store'], api);

  mkdirSync(join(root, 'tmp'), { recursive: true });
  const log = openSync(join(root, 'tmp', 'phone-test-servers.log'), 'w');
  const start = (...args) =>
    spawn(python, ['-m', ...args], {
      cwd: api,
      env: { ...process.env, ...env },
      stdio: ['ignore', log, log],
      windowsHide: true,
    });
  const programs = [
    start(
      'uvicorn',
      'main:app',
      '--port',
      String(PORT),
      '--no-access-log',
      '--log-level',
      'warning',
    ),
    ...['quick', 'slow'].map((queue) =>
      start(
        ...['celery', '-A', 'worker', 'worker', '-P', 'solo', '-l', 'ERROR', '-Q', queue],
        ...['-n', `phone-${queue}@%h`],
      ),
    ),
  ];
  const stop = async () => {
    for (const { pid } of programs) {
      // On Windows, kill() leaves behind what the program started.
      if (process.platform === 'win32')
        spawnSync('taskkill', ['/PID', String(pid), '/T', '/F'], { windowsHide: true });
      else process.kill(pid);
    }
    await run(
      'database',
      'docker',
      sql('postgres', `DROP DATABASE IF EXISTS ${DATABASE} WITH (FORCE)`),
    );
  };
  try {
    return { address: `http://${seenFrom}:${PORT}`, ...(await makeStudy()), stop };
  } catch (error) {
    await stop();
    throw error;
  }
}

async function until(name, look) {
  const end = Date.now() + 60_000;
  for (;;) {
    const found = await look().catch(() => undefined);
    if (found) return found;
    if (Date.now() > end) throw new Error(`${name} did not come. See tmp/phone-test-servers.log`);
    await new Promise((go) => setTimeout(go, 300));
  }
}

async function makeStudy() {
  const at = `http://127.0.0.1:${PORT}/api`;
  await until('The API', async () => (await fetch(`${at}/health`)).ok);
  const cookies = new Map();
  /** As the researcher's browser does. */
  const ask = async (method, path, body, more = {}) => {
    const answer = await fetch(`${at}/v1${path}`, {
      method,
      headers: {
        ...{ origin: WEB, 'content-type': 'application/json', ...more },
        cookie: [...cookies].map((pair) => pair.join('=')).join('; '),
      },
      body: body && JSON.stringify(body),
    });
    for (const line of answer.headers.getSetCookie()) {
      const [, name, value] = /^([^=]+)=([^;]*)/.exec(line);
      cookies.set(name, value);
    }
    const text = await answer.text();
    if (!answer.ok) throw new Error(`${method} ${path}: ${answer.status} ${text}`);
    return text ? JSON.parse(text) : undefined;
  };
  const email = `amina-${randomUUID().slice(0, 8)}@example.com`;
  await ask('POST', '/auth/sign-up', { full_name: 'Amina Mfano', email, password: PASSWORD });
  const token = await until('The email', async () => {
    const query = encodeURIComponent(`to:"${email}"`);
    const { messages } = await (await fetch(`${INBOX}/search?query=${query}`)).json();
    const mail = await (await fetch(`${INBOX}/message/${messages[0].ID}`)).json();
    return /#(\S+)/.exec(mail.Text)?.[1];
  });
  await ask('POST', '/auth/confirm-email', { token, password: PASSWORD });
  const { id } = await ask('POST', '/projects', {
    title: 'Water in Bahi',
    starting_point: 'topic',
  });
  const project = `/projects/${id}`;
  const form = await ask('POST', `${project}/instruments`, {
    kind: 'questionnaire',
    title: 'House',
  });
  const version = (row) => ({ 'if-match': String(row.draft.row_version) });
  const text = { title: 'House', definition: HOUSE };
  const saved = await ask('PUT', `${project}/instruments/${form.id}/draft`, text, version(form));
  const number = saved.draft.number;
  const publish = `${project}/instruments/${form.id}/versions/${number}/publish`;
  await ask('POST', publish, undefined, version(saved));
  const operator = await ask('POST', `${project}/operators`, { name: 'Juma' });
  await ask('POST', `${project}/operators/${operator.id}/forms`, {
    ...{ instrument_id: form.id, number, target: 30 },
  });
  const { code } = await ask('POST', `${project}/operators/${operator.id}/code`);
  return { code, ask, project };
}
