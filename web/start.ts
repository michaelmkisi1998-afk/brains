// Starts the live site: node web/start.ts. It stops with the name of a wrong setting, never its value.

const KEYS = /^(BRAINS|ANTHROPIC|MODAL)_|^(DATABASE|REDIS)_URL$/;
const KNOWN = new Set(['BRAINS_FILES_URL', 'BRAINS_API_URL']);

export function faults(env: Record<string, string | undefined>): string[] {
  const found: string[] = [];
  const store = env.BRAINS_FILES_URL ?? '';
  const { protocol, hostname } = URL.canParse(store) ? new URL(store) : {};
  if (!store) found.push('BRAINS_FILES_URL is missing');
  else if (protocol !== 'https:' || !hostname?.endsWith('.eu.r2.cloudflarestorage.com')) {
    found.push('BRAINS_FILES_URL must be the EU address of Cloudflare R2');
  }
  if (env.RAILWAY_TCP_PROXY_DOMAIN) {
    found.push('This service has a TCP proxy. Remove it: only the web address may lead here');
  }
  for (const name of Object.keys(env).sort()) {
    // The site faces the internet, so it holds no key at all.
    if (env[name] && KEYS.test(name) && !KNOWN.has(name)) {
      found.push(`${name} does not belong to this service. Remove it here`);
    }
  }
  return found;
}

if (import.meta.main) {
  const found = faults(process.env);
  if (found.length > 0) {
    console.error(['The site did not start:', ...found.map((f) => `- ${f}`)].join('\n'));
    process.exit(1);
  }
  await import(new URL('server.js', import.meta.url).href);
}
