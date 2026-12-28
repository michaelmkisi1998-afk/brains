// Refreshes the virus list that the sandbox reads. Run it daily: after 7 days no file is accepted.
// This container has a network, so it never sees an uploaded file.
import { join } from 'node:path';
import { root, run } from './run.mjs';

const image = 'brains-sandbox:dev';
const show = process.argv.includes('--show');
for (const [name, args] of [
  [
    'sandbox image',
    [
      ...['build', '--quiet', '--tag', image],
      ...['--file', join(root, 'api', 'sandbox', 'Dockerfile'), join(root, 'api')],
    ],
  ],
  [
    'virus list',
    [
      ...['run', '--rm', '--name', 'brains-virus-list', '--read-only', '--cap-drop', 'ALL'],
      ...['--security-opt', 'no-new-privileges', '--memory', '3g', '--tmpfs', '/tmp:size=512m'],
      ...['--mount', 'type=volume,source=brains_clamav,target=/var/lib/clamav', image],
      ...['freshclam', '--config-file=/etc/freshclam-brains.conf', '--stdout'],
    ],
  ],
]) {
  const { code, output, seconds } = await run(name, 'docker', args, { show });
  if (code !== 0) {
    console.error(`FAIL  ${name}\n${output}`);
    process.exit(1);
  }
  console.log(`pass  ${name}  (${seconds.toFixed(1)} s)`);
}
