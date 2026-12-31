import { afterEach, expect, it, vi } from 'vitest';

const usual = process.argv;
afterEach(() => {
  process.argv = usual;
  vi.unstubAllEnvs();
});
const load = async (command: string, address: string) => {
  process.argv = ['node', 'expo', command, '--platform', 'android'];
  vi.stubEnv('EXPO_PUBLIC_BRAINS_ADDRESS', address);
  vi.resetModules();
  return (await import('../../app.config')).default.slug;
};

it.each(['prebuild', 'run:android', 'export:embed'])(
  'does not make an app without an address: %s',
  async (command) => {
    await expect(load(command, '')).rejects.toThrow('EXPO_PUBLIC_BRAINS_ADDRESS');
    expect(await load(command, 'https://brains.example')).toBe('brains');
  },
);

it('needs no address for a check, and never takes one without HTTPS', async () => {
  expect(await load('export', '')).toBe('brains');
  await expect(load('export', 'http://brains.example')).rejects.toThrow('https://');
});
