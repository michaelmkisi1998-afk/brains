import { spawn } from 'node:child_process';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';

export const root = fileURLToPath(new URL('..', import.meta.url));

/** The API's own Python, for programs that must stop when they are told to. */
export const python = join(
  root,
  'api',
  '.venv',
  ...(process.platform === 'win32' ? ['Scripts', 'python.exe'] : ['bin', 'python']),
);

/** Run one command. Resolves with its exit code and output, and never throws. */
export function run(name, command, args, { cwd = root, env = {}, show = false } = {}) {
  return new Promise((resolve) => {
    const started = Date.now();
    const child = spawn(command, args, {
      cwd,
      env: { ...process.env, ...env },
      stdio: show ? 'inherit' : 'pipe',
      windowsHide: true,
    });
    let output = '';
    child.stdout?.on('data', (d) => {
      output += d;
    });
    child.stderr?.on('data', (d) => {
      output += d;
    });
    child.on('error', (e) => resolve({ name, code: 1, output: String(e), seconds: 0 }));
    child.on('close', (code) =>
      resolve({ name, code: code ?? 1, output, seconds: (Date.now() - started) / 1000 }),
    );
  });
}

/** Run steps side by side, print each result, and return true if all passed. */
export async function together(steps) {
  const results = await Promise.all(steps);
  for (const r of results) {
    console.log(`${r.code === 0 ? 'pass' : 'FAIL'}  ${r.name}  (${r.seconds.toFixed(1)} s)`);
    if (r.code !== 0) console.log(r.output.trim());
  }
  return results.every((r) => r.code === 0);
}
