// Makes the web app's typed API client from the API itself. Use --check to see if it is up to date.
import { existsSync, readFileSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import openapi, { astToString } from 'openapi-typescript';
import { root, run } from './run.mjs';

const file = join(root, 'web', 'lib', 'api-types.ts');
const { code, output } = await run('contract', 'uv', ['run', 'python', 'openapi.py'], {
  cwd: join(root, 'api'),
});
if (code !== 0) {
  console.error(output);
  process.exit(1);
}
const start = output.indexOf('{"openapi"');
const types = astToString(await openapi(JSON.parse(output.slice(start))));
const made = `// Made by "npm run api-client". Do not edit.\n${types}`;
const now = existsSync(file) ? readFileSync(file, 'utf8') : '';
if (process.argv.includes('--check')) {
  if (now !== made) {
    console.error('The API changed. Run "npm run api-client".');
    process.exit(1);
  }
} else {
  writeFileSync(file, made);
  console.log(now === made ? 'No change' : 'Client updated');
}
