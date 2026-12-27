import { existsSync, globSync } from 'node:fs';
import { homedir } from 'node:os';
import { join } from 'node:path';
import { run } from './run.mjs';

// A new winget install is not on PATH until the terminal restarts, so look in its folder too.
const winget = join(homedir(), 'AppData/Local/Microsoft/WinGet/Packages');
const found = existsSync(winget)
  ? globSync('Gitleaks.Gitleaks_*/gitleaks.exe', { cwd: winget }).map((f) => join(winget, f))
  : [];
const gitleaks = found[0] ?? 'gitleaks';

const staged = process.argv.includes('--staged');
const args = staged
  ? ['git', '--staged', '--redact', '--no-banner']
  : ['git', '--redact', '--no-banner'];
const { code, output } = await run('secrets', gitleaks, args);
if (code !== 0) console.log(output);
console.log(code === 0 ? 'pass  secret scan' : 'FAIL  secret scan');
process.exit(code);
