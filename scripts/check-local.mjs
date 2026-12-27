// The full check on this PC: starts the services, then runs everything GitHub runs.
import { join } from 'node:path';
import { root, run } from './run.mjs';

for (const args of [
  ['compose', 'up', '-d', '--wait', 'postgres', 'redis', 'mail'],
  ['build', '--quiet', '--tag', 'brains-sandbox:dev', join(root, 'api', 'sandbox')],
]) {
  const { code, output } = await run('services', 'docker', args);
  if (code !== 0) {
    console.error(output);
    process.exit(1);
  }
}
const { code } = await run('full check', process.execPath, ['scripts/check.mjs', 'full'], {
  show: true,
});
process.exit(code);
