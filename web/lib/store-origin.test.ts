import { expect, test } from 'vitest';
import { storeOrigin } from './store-origin';

test.each([
  [{ BRAINS_FILES_URL: 'http://127.0.0.1:57070' }, 'http://127.0.0.1:57070'],
  [
    { BRAINS_FILES_URL: 'http://inside:7070', BRAINS_FILES_PUBLIC_URL: 'https://a.example/x?y' },
    'https://a.example',
  ],
  [{ BRAINS_FILES_URL: 'http://a.example', BRAINS_FILES_PUBLIC_URL: '' }, 'http://a.example'],
  [{}, null],
  [{ BRAINS_FILES_URL: "*; script-src 'unsafe-inline'" }, null],
  [{ BRAINS_FILES_URL: 'data:x' }, null],
])('%j gives %s', (env, origin) => {
  expect(storeOrigin(env)).toBe(origin);
});
