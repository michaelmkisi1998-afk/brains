// Makes .env for this PC with new random keys. Never replaces one that exists.
import { randomBytes } from 'node:crypto';
import { existsSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import { root } from './run.mjs';

export function makeEnv() {
  const file = join(root, '.env');
  if (existsSync(file)) return;
  const secret = () => randomBytes(32).toString('base64');
  const lines = [
    '# Settings for this PC only. Never commit this file.',
    'BRAINS_ENVIRONMENT=local',
    'BRAINS_WEB_ADDRESS=http://localhost:3000',
    'BRAINS_DATABASE_URL=postgresql+psycopg://brains_app:local@127.0.0.1:55432/brains',
    'BRAINS_MIGRATION_URL=postgresql+psycopg://brains_owner:local@127.0.0.1:55432/brains',
    'BRAINS_REDIS_URL=redis://127.0.0.1:56379/0',
    `BRAINS_ENCRYPTION_KEY=${secret()}`,
    `BRAINS_SCHEDULE_SECRET=${secret()}`,
    'BRAINS_MAIL_URL=smtp://127.0.0.1:51025',
    'BRAINS_MAIL_FROM=BRAINS <no-reply@brains.example>',
    'BRAINS_TRUSTED_PROXIES=0',
    '# The email of the account that will own BRAINS. Used once by: npm run owner',
    'BRAINS_OWNER_EMAIL=',
  ];
  writeFileSync(file, `${lines.join('\n')}\n`, { mode: 0o600 });
  console.log('Made .env for this PC.');
}
