import { expect, test } from 'vitest';
import { faults } from './start';

const store = 'https://abc.eu.r2.cloudflarestorage.com';

test('the live settings start', () => {
  expect(faults({ BRAINS_FILES_URL: store, PORT: '3000' })).toEqual([]);
});

test.each([
  '',
  undefined,
  'http://127.0.0.1:57070',
  'http://abc.eu.r2.cloudflarestorage.com',
  'https://abc.r2.cloudflarestorage.com',
  'https://eu.r2.cloudflarestorage.com.elsewhere.test',
  'rubbish',
])('a store that is not the live one is refused: %s', (value) => {
  const found = faults({ BRAINS_FILES_URL: value });
  expect(found).toHaveLength(1);
  expect(found[0]).toMatch(/^BRAINS_FILES_URL (is missing|must be)/);
  if (value) expect(found[0]).not.toContain(value);
});

test('the site refuses to hold a key', () => {
  const found = faults({ BRAINS_FILES_URL: store, BRAINS_DATABASE_URL: 'x', BRAINS_AI_KEY: 'y' });
  expect(found).toEqual([
    'BRAINS_AI_KEY does not belong to this service. Remove it here',
    'BRAINS_DATABASE_URL does not belong to this service. Remove it here',
  ]);
});

test.each(['DATABASE_URL', 'REDIS_URL', 'ANTHROPIC_API_KEY', 'MODAL_TOKEN_SECRET', 'BRAINS_NEW'])(
  'whatever the site does not know is refused: %s',
  (name) => {
    expect(faults({ BRAINS_FILES_URL: store, [name]: 'x' })).toEqual([
      `${name} does not belong to this service. Remove it here`,
    ]);
  },
);

test('the site has an address but no TCP proxy', () => {
  const env = { BRAINS_FILES_URL: store, RAILWAY_PUBLIC_DOMAIN: 'x.test' };
  expect(faults(env)).toEqual([]);
  expect(faults({ ...env, RAILWAY_TCP_PROXY_DOMAIN: 'y.test' })).toHaveLength(1);
});
