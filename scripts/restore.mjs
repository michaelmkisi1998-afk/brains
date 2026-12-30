// Puts a backup into an EMPTY database:
// node scripts/restore.mjs <file with the private key> <newest, or a name> <its SHA-256, or unchecked>
// The settings come from the environment and are only named here, so no value is ever shown.
import { existsSync } from 'node:fs';
import { resolve } from 'node:path';
import { run } from './run.mjs';

const NAMES = [
  'BRAINS_RESTORE_URL',
  'BRAINS_FILES_URL',
  'BRAINS_BACKUP_BUCKET',
  'BRAINS_BACKUP_KEY',
  'BRAINS_BACKUP_SECRET',
];
const [identity = '', name = '', sum = ''] = process.argv.slice(2);
const missing = NAMES.filter((n) => !process.env[n]);
if (!existsSync(identity) || !name || !sum || missing.length > 0) {
  console.error(
    'Use: npm run restore -- <file with the private key> <newest, or a name> <SHA-256>',
  );
  console.error('The SHA-256 is in the log of the backup service. Without it, say unchecked.');
  if (missing.length > 0) console.error(`Missing: ${missing.join(', ')}`);
  process.exit(2);
}
const show = { show: true };
const build = ['build', '--quiet', '--tag', 'brains-backup:local'];
const file = ['--file', 'scripts/backup/Dockerfile', '.'];
const built = await run('image', 'docker', [...build, ...file], show);
const args = [
  ...['run', '--rm', '--interactive', '--user', 'root'], // The key file may be readable by its owner only.
  ...NAMES.flatMap((n) => ['--env', n]),
  ...['--mount', `type=bind,source=${resolve(identity)},target=/identity,readonly`],
  ...['brains-backup:local', 'sh', '/opt/backup/restore.sh', name, sum],
];
process.exit(built.code || (await run('restore', 'docker', args, show)).code);
