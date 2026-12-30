import { expect, test } from 'vitest';
import config from '../next.config';
import { lookAt, served } from './look';

test("the site passes on only what a browser needs, never the clock's own addresses", async () => {
  const rules = await config.rewrites?.();
  if (!Array.isArray(rules)) throw new Error('The rules moved');
  const sources = rules.map((rule) => rule.source);
  expect(sources).toEqual(['/api/health', '/api/v1/:path*', '/api/look/api/v1/:path*']);
  // The owner's look at a project has an address of its own, and the site must know it.
  const look = served(`/api/v1/projects/${lookAt('p')}/research`);
  expect(sources.some((source) => look.startsWith(source.replace(':path*', '')))).toBe(true);
  expect(
    sources.some((source) => '/api/internal/daily'.startsWith(source.replace(':path*', ''))),
  ).toBe(false);
  for (const { source, destination } of rules) {
    expect(destination).toBe(`http://127.0.0.1:8010${source}`);
  }
});
