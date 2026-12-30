// Writes the rules of both R2 buckets to tmp/r2, for: node scripts/r2-rules.mjs https://the-site
// It changes nothing at Cloudflare. docs/deploy.md says how to put them there.
import { cpSync, mkdirSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import { root } from './run.mjs';

const site = process.argv[2] ?? '';
const url = URL.canParse(site) ? new URL(site) : null;
if (url?.protocol !== 'https:' || url.origin !== site || url.hostname === 'localhost') {
  console.error('Give the live address and nothing after it, such as https://brains.example');
  process.exit(1);
}
const to = join(root, 'tmp', 'r2');
mkdirSync(to, { recursive: true });
cpSync(join(root, 'scripts', 'r2'), to, { recursive: true });
const cors = {
  rules: [
    {
      id: 'Uploads from the site',
      allowed: { origins: [site], methods: ['PUT'], headers: ['content-type'] },
      maxAgeSeconds: 3600,
    },
  ],
};
writeFileSync(join(to, 'files-cors.json'), `${JSON.stringify(cors, null, 2)}\n`);
console.log(`Written to ${to}`);
