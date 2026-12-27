// Turns on the commit hook. Does nothing where there is no Git folder, such as a hosting build.
import { existsSync } from 'node:fs';
import { join } from 'node:path';
import { root, run } from './run.mjs';

if (existsSync(join(root, '.git'))) {
  await run('hooks', 'git', ['config', 'core.hooksPath', 'scripts/hooks']);
}
