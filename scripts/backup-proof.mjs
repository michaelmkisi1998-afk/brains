// Proves the backup and the way back, with servers of its own that it removes again:
// node scripts/backup-proof.mjs
import { randomBytes } from 'node:crypto';
import { mkdtempSync, readFileSync, rmSync } from 'node:fs';
import { createServer } from 'node:http';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { python, root, run } from './run.mjs';

const id = `brains-proof-${randomBytes(4).toString('hex')}`;
const [pg, files] = [`${id}-pg`, `${id}-files`];
const image = `${id}-image`;
const secret = randomBytes(24).toString('hex');
const encryption = randomBytes(32).toString('base64');
const folder = mkdtempSync(join(tmpdir(), 'brains-proof-'));
const MARK = 'Maneno ya mtafiti';
let checks = 0;

async function docker(...args) {
  const { code, output } = await run('docker', 'docker', args);
  if (code !== 0) throw new Error(`docker ${args.slice(0, 3).join(' ')}\n${output}`);
  return output.trim();
}
const sql = (database, text, user = 'brains_owner') =>
  docker(
    ...['exec', '--env', 'PGPASSWORD=local', pg, 'psql', '-h', '127.0.0.1', '-XAtq'],
    ...['-v', 'ON_ERROR_STOP=1', '-U', user, '-d', database, '-c', text],
  );
function is(words, good) {
  if (!good) throw new Error(`FAIL  ${words}`);
  checks += 1;
  console.log(`pass  ${words}`);
}

const told = [];
const api = createServer(async (request, response) => {
  let body = '';
  for await (const part of request) body += part;
  const right = request.headers['x-schedule-secret'] === secret;
  told.push([request.method, request.url, right, JSON.parse(body)]);
  response.end();
});
// On Windows only this PC can reach it, so its firewall has nothing to ask.
await new Promise((r) => api.listen(0, process.platform === 'win32' ? '127.0.0.1' : '0.0.0.0', r));

const address = (role, database, password = 'local') =>
  `postgresql+psycopg://${role}:${password}@${pg}:5432/${database}`;
const settings = {
  BRAINS_BACKUP_URL: address('brains_backup', 'brains'),
  BRAINS_FILES_URL: `http://${files}:7070`,
  BRAINS_BACKUP_BUCKET: 'brains-backups',
  BRAINS_BACKUP_KEY: 'local',
  BRAINS_BACKUP_SECRET: 'localsecret',
  BRAINS_API_URL: `http://host.docker.internal:${api.address().port}`,
  BRAINS_SCHEDULE_SECRET: secret,
};
const restoring = { BRAINS_RESTORE_URL: address('brains_owner', 'restored') };
/** Runs a command in the backup image. Gives its exit code and all that it printed. */
function tool(command, changed = {}, key = 'identity') {
  const env = { ...settings, ...changed };
  return run(
    'tool',
    'docker',
    [
      ...['run', '--rm', '--network', id, '--add-host', 'host.docker.internal:host-gateway'],
      ...Object.entries(env).flatMap(([n, v]) => ['--env', `${n}=${v}`]),
      ...['--user', 'root', '--mount', `type=bind,source=${folder},target=/keys`],
      ...[image, 'sh', '-c', `[ ! -f /keys/${key} ] || cp /keys/${key} /identity; ${command}`],
    ],
    {},
  );
}

let failed = false;
try {
  await docker('build', '--quiet', '--tag', image, '--file', 'scripts/backup/Dockerfile', '.');
  await docker('network', 'create', id);
  const compose = readFileSync(join(root, 'compose.yaml'), 'utf8');
  const gateway = /image: (versity\/versitygw@\S+)/.exec(compose)[1];
  await docker(
    ...['run', '--detach', '--name', pg, '--network', id, '--publish', '127.0.0.1::5432'],
    ...['--env', 'POSTGRES_USER=brains_owner', '--env', 'POSTGRES_PASSWORD=local'],
    ...['--env', 'POSTGRES_DB=brains', 'postgres:18-alpine'],
  );
  await docker(
    ...['run', '--detach', '--name', files, '--network', id, '--env', 'ROOT_ACCESS_KEY=local'],
    ...['--env', 'ROOT_SECRET_KEY=localsecret', '--publish', '127.0.0.1::7070'],
    ...['--tmpfs', '/files', gateway, 'posix', '/files'],
  );
  const end = Date.now() + 60_000;
  while (!(await sql('brains', 'SELECT 1').catch(() => ''))) {
    if (Date.now() > end) throw new Error('Postgres did not start');
    await new Promise((r) => setTimeout(r, 500));
  }
  for (const file of ['api/migrations/roles.sql', 'scripts/local-passwords.sql'])
    await sql('brains', readFileSync(join(root, file), 'utf8'));
  const port = (await docker('port', pg, '5432')).split(':').at(-1);
  const migrate = (database) =>
    run('migrate', python, ['migrate.py'], {
      cwd: join(root, 'api'),
      env: {
        BRAINS_MIGRATION_URL: `postgresql+psycopg://brains_owner:local@127.0.0.1:${port}/${database}`,
      },
    });
  const first = await migrate('brains');
  is(
    'one command migrates and loads the rules',
    first.code === 0 && /[1-9]\d* new/.test(first.output),
  );
  is('it is safe to repeat', (await migrate('brains')).output.includes(' 0 new rule packs'));
  const id_of = (n) => `01a2c514-0000-7000-8000-00000000000${n}`;
  const [boss, gone, banned, kept] = [1, 2, 3, 4].map(id_of);
  await sql(
    'brains',
    `INSERT INTO users (id, email, full_name, is_admin, is_owner)
       VALUES ('${boss}', 'boss@example.com', 'Boss', true, true);
     INSERT INTO users (id, email, full_name) VALUES
       ('${gone}', 'gone@example.com', '${MARK}'), ('${banned}', 'banned@example.com', 'B'),
       ('${kept}', 'kept@example.com', 'K');
     UPDATE users SET status = 'removed', removed_at = now() - interval '31 days'
       WHERE id = '${gone}';
     INSERT INTO sessions (id, user_id, token_hash, expires_at)
       VALUES (uuidv7(), '${kept}', 'a', now() + interval '1 day');
     INSERT INTO one_time_tokens (id, user_id, purpose, token_hash, expires_at)
       VALUES (uuidv7(), '${kept}', 'reset_password', 'b', now() + interval '1 hour');
     INSERT INTO projects (id, title, starting_point) VALUES (uuidv7(), '${MARK}', 'topic');`,
  );
  const store = `http://127.0.0.1:${(await docker('port', files, '7070')).split(':').at(-1)}`;
  /** Runs our own Python as the worker would, on one of the two databases. */
  const program = (database, args, key = encryption) => {
    const at = (role) => `postgresql+psycopg://${role}:local@127.0.0.1:${port}/${database}`;
    const env = {
      BRAINS_ENVIRONMENT: 'local',
      BRAINS_WEB_ADDRESS: 'http://localhost:3000',
      BRAINS_DATABASE_URL: at('brains_app'),
      BRAINS_PRIVACY_URL: at('brains_privacy'),
      BRAINS_VIEW_URL: at('brains_viewer'),
      BRAINS_REDIS_URL: 'redis://127.0.0.1:1/0', // Nothing is there, and nothing needs it.
      BRAINS_ENCRYPTION_KEY: key,
      BRAINS_SCHEDULE_SECRET: secret,
      BRAINS_MAIL_URL: 'smtp://127.0.0.1:1',
      BRAINS_MAIL_FROM: 'BRAINS <no-reply@example.com>',
      BRAINS_ADDRESS_HEADER: 'none',
      BRAINS_FILES_URL: store,
      BRAINS_FILES_PUBLIC_URL: store,
      BRAINS_FILES_BUCKET: 'brains-files',
      BRAINS_FILES_KEY: 'local',
      BRAINS_FILES_SECRET: 'localsecret',
    };
    return run('program', python, args, { cwd: join(root, 'api'), env });
  };

  is('a bucket is ready', (await tool('. /opt/backup/store.sh; store PUT "" --fail')).code === 0);
  is('and one for the files', (await program('brains', ['-m', 'core.store'])).code === 0);
  await tool('age-keygen -o /keys/identity; age-keygen -o /keys/other; chmod a+r /keys/*');
  const recipient = /public key: (age1\w+)/.exec(readFileSync(join(folder, 'identity'), 'utf8'))[1];
  settings.BRAINS_BACKUP_RECIPIENT = recipient;

  const bad = { BRAINS_BACKUP_URL: address('brains_backup', 'brains', 'wrong') };
  is('a failed dump saves nothing', (await tool('sh /opt/backup/backup.sh', bad)).code !== 0);
  is('and does not say that it worked', told.length === 0);
  const refuses = async (words, changed, told) => {
    const { code, output } = await tool('sh /opt/backup/backup.sh', changed);
    is(words, code === 2 && output.includes(told) && !output.includes('SECRET-KEY-1MARK'));
  };
  const as = (value) => ({ BRAINS_BACKUP_URL: value });
  await refuses(
    'only the backup role may back up',
    as(address('brains_app', 'brains')),
    'the role',
  );
  const far = address('brains_backup', 'brains').replace(pg, 'db.example.test');
  await refuses('a database far away needs a proven name', as(far), 'sslmode=verify-full');
  const loose = as(`${far}?sslmode=require`);
  await refuses('encrypted without that is not enough', loose, 'sslmode=verify-full');
  const half = { BRAINS_BACKUP_RECIPIENT: 'AGE-SECRET-KEY-1MARK' };
  await refuses('a private key in the wrong place is not repeated', half, 'starts with age1');
  await refuses('it takes no setting of another service', restoring, 'BRAINS_RESTORE_URL does not');
  await refuses('nor a key of a supplier', { DATABASE_URL: 'x' }, 'DATABASE_URL does not');
  await refuses('nor any setting of Modal', { MODAL_NEW: 'x' }, 'MODAL_NEW does not');
  const outside = 'https://brains.example/x.internal';
  await refuses('it knocks only at the private address', { BRAINS_API_URL: outside }, 'private');
  /** Restores, and types the answer. */
  const restore = (name, sum = 'unchecked', answer = 'yes', key = 'identity') =>
    tool(`echo ${answer} | sh /opt/backup/restore.sh ${name} ${sum}`, restoring, key);
  await sql('postgres', 'CREATE DATABASE restored');
  is('so there is no backup yet', (await restore('newest')).output.includes('There is no backup'));

  const made = await tool('sh /opt/backup/backup.sh');
  is(`a backup is made: ${made.output.trim()}`, made.code === 0);
  const [, name, size, sum] = /Saved (\S+), (\d+) bytes, SHA-256 (\w{64})/.exec(made.output);
  const body = { name, bytes: Number(size), sha256: sum };
  is(
    'the API is told its name, size and sum, with the secret',
    JSON.stringify(told) === JSON.stringify([['POST', '/api/internal/backup-made', true, body]]),
  );
  const shown = Object.entries(settings).filter(([n]) => /SECRET$/.test(n));
  is('it shows no secret', !shown.some(([, value]) => made.output.includes(value)));
  const raw = await tool(
    `. /opt/backup/store.sh; store GET ${name} --output /tmp/x; head -c 21 /tmp/x; grep -c "${MARK}\\|PGDMP" /tmp/x`,
  );
  is(
    'what is stored is encrypted',
    raw.output.startsWith('age-encryption.org/v1') && raw.output.trim().endsWith('0'),
  );

  // What happens after the backup: the 30 days of one person are over, and another is banned.
  const later = await program('brains', [
    '-c',
    `
import sys
from uuid import UUID
from core import jobs
from core.database import transaction
from core.models import Job, User
from modules.hq import markers, people, purge
boss, gone, banned = map(UUID, sys.argv[1:])
waiting = []
jobs.send = lambda id, queue, wait=0, last=False: waiting.append(id)
with transaction(user=boss) as db:
    people.ban(db, db.get(User, boss), banned, "Because", False)
purge.purge(Job())
assert waiting, "The ban was not written down"
for id in waiting:
    jobs.run(id)
print("done")
`,
    ...[boss, gone, banned],
  ]);
  is('then one person is deleted and one is banned', later.output.trim().endsWith('done'));
  const states = async (database) =>
    (await sql(database, 'SELECT status FROM users ORDER BY id')).split(/\s+/).join(' ');
  is('as they should be', (await states('brains')) === 'active closed banned active');

  // Someone with only the backup key puts files of their own beside ours.
  for (const planted of ['db/zzz.dump.age', 'db/2999-01-01T000000Z.dump.age'])
    await tool(`. /opt/backup/store.sh; echo x >x; store PUT ${planted} --fail --upload-file x`);
  const refused = await restore('newest', 'f'.repeat(64));
  is('a file that is not the one written down is refused', refused.code === 6);
  is(
    'planted names are named, and never chosen',
    /1 files .* name that we never give/.test(refused.output) &&
      /1 backups say they are from the future/.test(refused.output) &&
      refused.output.includes(`Backup:   ${name}`),
  );
  is('nor by hand', (await restore('db/2999-01-01T000000Z.dump.age')).code === 5);
  is('without a yes nothing happens', (await restore('newest', sum, 'no')).code === 7);
  is('nor without a sum or a clear word', (await restore('newest', '')).code === 2);
  const wrong = await restore('newest', sum, 'yes', 'other');
  is('another key opens nothing', wrong.code !== 0 && wrong.output.includes('no identity matched'));
  const back = await restore('newest', sum);
  const time = name.slice(3, -9);
  is('it comes back', back.code === 0 && back.output.includes(`Restored ${name}`));
  is(
    'with a loud warning that names its time',
    back.output.includes(`BRAINS as it was at ${time}`),
  );
  is('it shows no password', !/:local|local@/.test(back.output));
  is('a database with tables is left alone', (await restore('newest', sum)).code === 3);

  const plan = `pg_dump --schema-only --restrict-key=x -h ${pg} -U brains_owner`;
  const same = await tool(
    `export PGPASSWORD=local; ${plan} brains >/tmp/a; ${plan} restored >/tmp/b; wc -l </tmp/a; diff /tmp/a /tmp/b`,
  );
  is(`tables, rules, rights and triggers are equal: ${same.output.trim()} lines`, same.code === 0);
  const tables = (
    await sql('brains', "SELECT tablename FROM pg_tables WHERE schemaname = 'public' ORDER BY 1")
  ).split('\n');
  let rows = 0;
  // Known to differ: what happened after the backup, and every sign-in and link, which is ended.
  const moved = 'users sessions one_time_tokens audit_events admin_reasons jobs'.split(' ');
  for (const table of tables.map((name) => name.trim()).filter((name) => !moved.includes(name))) {
    const text = `SELECT count(*), md5(coalesce(string_agg(t::text, '|' ORDER BY t::text), '')) FROM ${table} t`;
    const [here, there] = [await sql('brains', text), await sql('restored', text)];
    if (here !== there) throw new Error(`FAIL  ${table} differs`);
    rows += Number(here.split('|')[0]);
  }
  is(`the other ${tables.length - moved.length} tables hold the same ${rows} rows`, rows > 100);
  const people = "SELECT string_agg(email, ' ' ORDER BY id) FROM users";
  const all = 'boss@example.com gone@example.com banned@example.com kept@example.com';
  is('everyone from then is there', (await sql('restored', people)) === all);
  const open = `SELECT (SELECT count(*) FROM sessions WHERE revoked_at IS NULL)
    + (SELECT count(*) FROM one_time_tokens WHERE used_at IS NULL)`;
  is('every sign-in and link is ended', (await sql('restored', open)) === '0');
  is('which were open in the backup', (await sql('brains', open)) === '2');
  const count = (user) => sql('restored', 'SELECT count(*) FROM projects', user);
  is('row security still hides projects from the app', (await count('brains_app')) === '0');
  is('while the project is there', (await count('brains_owner')) === '1');
  is('the app can start on it', (await migrate('restored')).output.includes(' 0 new rule packs'));
  const temporary = "SELECT has_database_privilege('brains_app', 'restored', 'TEMP')";
  is('temporary tables are forbidden there too', (await sql('restored', temporary)) === 'f');
  const before = 'active removed active active';
  // As docs/deploy.md says, before the API starts.
  await sql(
    'restored',
    `INSERT INTO app_settings (id, name, value)
       VALUES (uuidv7(), 'maintenance', '"We are putting BRAINS back. Please come back later."')
       ON CONFLICT (name) DO UPDATE SET value = excluded.value`,
  );
  const closed = await program('restored', [
    '-c',
    `
from core import switches
from core.database import transaction
with transaction() as db:
    print(switches.now(db).maintenance)
`,
  ]);
  is('it can be closed before it starts', closed.output.includes('We are putting BRAINS back'));
  is('the deleted and the banned are back', (await states('restored')) === before);
  const other_key = await program(
    'restored',
    ['-m', 'modules.hq.replay', time, 'yes'],
    randomBytes(32).toString('base64'),
  );
  is(
    'the replay stops when it has another encryption key',
    other_key.code === 1 && other_key.output.includes('BRAINS_ENCRYPTION_KEY'),
  );
  is('and changes nothing then', (await states('restored')) === before);
  const replay = (...yes) => program('restored', ['-m', 'modules.hq.replay', time, ...yes]);
  const look = await replay();
  is('the replay first only shows', look.code === 0 && look.output.includes('Nothing was changed'));
  is('and changes nothing', (await states('restored')) === before);
  const right = 'active closed banned active';
  for (const times of ['once', 'twice']) {
    const { code, output } = await replay('yes');
    const now = await states('restored');
    if (code !== 0 || now !== right) console.log(now, output);
    is(`replayed ${times}, both stay so`, code === 0 && now === right);
  }
  const left = `SELECT count(*) FROM users WHERE email = 'gone@example.com' OR full_name = '${MARK}'`;
  is('nothing of the deleted person is left', (await sql('restored', left)) === '0');

  // Someone with only the key for files writes markers that look just like ours.
  const planted = await program('brains', [
    '-c',
    `
import sys
from datetime import UTC, datetime
from core import store
from modules.hq import markers
now = datetime.now(UTC)
for id in sys.argv[1:]:
    for action in ("deleted", "ban_undone", "remove_undone"):
        store.write_once(f"{markers.PLACE}{now:{markers.TIME}}-{action}-{id}", b"")
`,
    kept,
    banned,
  ]);
  is('six records are planted', planted.code === 0);
  const after = await replay('yes');
  is(
    'they delete nobody and free nobody',
    (await states('restored')) === 'active closed banned active',
  );
  is(
    'and all are named',
    after.code === 1 && after.output.split('so it was left out').length === 7,
  );
  const write = sql('brains', "DELETE FROM users WHERE email = 'x'", 'brains_backup');
  is(
    'the backup role cannot write',
    await write.then(
      () => false,
      (e) => /denied|read-only/.test(String(e)),
    ),
  );
  console.log(`\nAll ${checks} checks passed.`);
} catch (error) {
  failed = true;
  console.error(String(error));
} finally {
  api.close();
  for (const name of [pg, files]) await run('end', 'docker', ['rm', '--force', '--volumes', name]);
  await run('end', 'docker', ['network', 'rm', id]);
  await run('end', 'docker', ['image', 'rm', '--force', image]);
  rmSync(folder, { recursive: true, force: true });
}
process.exit(failed ? 1 : 0);
