import { afterEach, expect, test, vi } from 'vitest';
import { mayMove, nextScale, placeOf } from './world';

afterEach(() => vi.unstubAllGlobals());

const device = (less: boolean, about: object = {}) => {
  vi.stubGlobal('matchMedia', () => ({ matches: less }));
  vi.stubGlobal('navigator', about);
};

test('each page is in its own place', () => {
  expect(placeOf('/home')).toBe('hangar');
  expect(placeOf('/projects/new')).toBe('hangar');
  expect(placeOf('/projects/1/rules')).toBe('cockpit');
  expect(placeOf('/admin')).toBe('control');
  expect(placeOf('/admin/people')).toBe('control');
  expect(placeOf('/administrator')).toBe('hangar');
});

test('the scene moves only where it may, and never before HQ has answered', () => {
  device(false);
  expect(mayMove('full')).toBe(true);
  expect(mayMove('light')).toBe(true);
  expect(mayMove('still')).toBe(false);
  expect(mayMove(undefined)).toBe(false);
  device(true);
  expect(mayMove('full')).toBe(false);
  for (const about of [
    { deviceMemory: 2 },
    { connection: { saveData: true } },
    { connection: { effectiveType: 'slow-2g' } },
    { connection: { effectiveType: '2g' } },
  ]) {
    device(false, about);
    expect(mayMove('full'), JSON.stringify(about)).toBe(false);
  }
});

test('a slow device gets a smaller drawing first, then the still picture', () => {
  expect(nextScale(1, 33)).toBe(1);
  let scale: number | undefined = 1;
  const seen: number[] = [];
  while (scale) {
    seen.push(scale);
    scale = nextScale(scale, 90);
  }
  expect(seen).toEqual([1, 0.75, 0.5625, 0.5]);
  expect(nextScale(1, 400), 'hopeless').toBeUndefined();
});
