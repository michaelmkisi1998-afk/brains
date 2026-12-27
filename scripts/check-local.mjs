// The full check on this PC: starts the services, then runs everything GitHub runs.
import { run } from './run.mjs';

const node = process.execPath;
for (const [name, command, args] of [
  ['services', 'docker', ['compose', 'up', '-d', '--wait', 'postgres', 'redis', 'mail', 'files']],
  ['sandbox image and virus list', node, ['scripts/virus-list.mjs']],
]) {
  const { code, output } = await run(name, command, args);
  if (code !== 0) {
    console.error(output);
    process.exit(1);
  }
}
const { code } = await run('full check', node, ['scripts/check.mjs', 'full'], { show: true });
process.exit(code);
