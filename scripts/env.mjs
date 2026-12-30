// Makes .env for this PC with new random keys. In one that exists, it only adds missing lines.
import { randomBytes } from 'node:crypto';
import { appendFileSync, existsSync, readFileSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import { parseEnv } from 'node:util';
import { root } from './run.mjs';

const secret = () => randomBytes(32).toString('base64');
const settings = {
  BRAINS_ENVIRONMENT: 'local',
  BRAINS_WEB_ADDRESS: 'http://localhost:3000',
  BRAINS_DATABASE_URL: 'postgresql+psycopg://brains_app:local@127.0.0.1:55432/brains',
  BRAINS_MIGRATION_URL: 'postgresql+psycopg://brains_owner:local@127.0.0.1:55432/brains',
  BRAINS_PRIVACY_URL: 'postgresql+psycopg://brains_privacy:local@127.0.0.1:55432/brains',
  BRAINS_VIEW_URL: 'postgresql+psycopg://brains_viewer:local@127.0.0.1:55432/brains',
  BRAINS_REDIS_URL: 'redis://127.0.0.1:56379/0',
  BRAINS_ENCRYPTION_KEY: secret(),
  BRAINS_SCHEDULE_SECRET: secret(),
  BRAINS_MAIL_URL: 'smtp://127.0.0.1:51025',
  BRAINS_MAIL_FROM: 'BRAINS <no-reply@brains.example>',
  BRAINS_ADDRESS_HEADER: 'none',
  BRAINS_FILES_URL: 'http://127.0.0.1:57070',
  BRAINS_FILES_PUBLIC_URL: '',
  BRAINS_FILES_BUCKET: 'brains-files',
  BRAINS_FILES_KEY: 'local',
  BRAINS_FILES_SECRET: 'localsecret',
  BRAINS_OWNER_EMAIL: '',
  BRAINS_AI_KEY: '',
};
const notes = {
  BRAINS_FILES_PUBLIC_URL: 'Where browsers reach the file store, if not at BRAINS_FILES_URL.',
  BRAINS_OWNER_EMAIL: 'The email of the account that will own BRAINS. Used once by: npm run owner',
  BRAINS_AI_KEY:
    'The key from the Claude Console. Without it, AI features say they are not set up.',
};
const line = ([name, value]) => `${notes[name] ? `# ${notes[name]}\n` : ''}${name}=${value}\n`;

export function makeEnv(file = join(root, '.env')) {
  fill(file);
  // The web app never reads .env. It needs only to know where browsers reach the file store.
  const now = parseEnv(readFileSync(file, 'utf8'));
  for (const name of ['BRAINS_FILES_URL', 'BRAINS_FILES_PUBLIC_URL']) {
    process.env[name] ??= now[name] ?? '';
  }
}

function fill(file) {
  const all = Object.entries(settings);
  if (!existsSync(file)) {
    const text = `# Settings for this PC only. Never commit this file.\n${all.map(line).join('')}`;
    writeFileSync(file, text, { mode: 0o600 });
    console.log('Made .env for this PC.');
    return;
  }
  const now = readFileSync(file, 'utf8');
  const has = (name) => new RegExp(`^\\s*(export\\s+)?${name}\\s*=`, 'mi').test(now);
  const missing = all.filter(([name]) => !has(name));
  if (missing.length === 0) return;
  // These values are for this PC only, so they must never fill a gap in real settings.
  if (!/^\s*(export\s+)?BRAINS_ENVIRONMENT\s*=\s*["']?local["']?\s*$/im.test(now)) {
    throw new Error('.env has missing lines and is not for this PC, so it was left alone.');
  }
  appendFileSync(
    file,
    `${now === '' || now.endsWith('\n') ? '' : '\n'}${missing.map(line).join('')}`,
  );
  console.log(`Added to .env: ${missing.map(([name]) => name).join(', ')}`);
}
