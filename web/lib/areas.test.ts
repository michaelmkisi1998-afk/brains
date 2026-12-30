import { expect, test } from 'vitest';
import { areaPath, TABS, tabOf, whereIn } from './areas';

const ID = '0193f1c2-0000-7000-8000-000000000001';

test('every page of a project knows its area', () => {
  expect(whereIn('/projects/p')).toEqual({ project: 'p', area: 'briefing', document: undefined });
  expect(whereIn('/projects/p/mock-exam')?.area).toBe('inspection');
  expect(whereIn('/projects/p/chapters/new')).toEqual({
    project: 'p',
    area: 'dossier',
    document: undefined,
  });
  expect(whereIn(`/projects/p/chapters/${ID}/check`)?.document).toBe(ID);
  expect(whereIn('/projects/p/solutions/s')?.area).toBe('recon');
  for (const other of ['/home', '/projects/new', '/admin/people', '/'])
    expect(whereIn(other)).toBeUndefined();
});

test('each area stands under one tab, and its address leads back to it', () => {
  const all = TABS.flat();
  expect(new Set(all).size).toBe(all.length);
  for (const area of all) {
    expect(whereIn(areaPath('p', area))?.area).toBe(area);
    expect(tabOf(area)).toContain(area);
  }
});

test('the chosen document goes along only where there is one', () => {
  expect(areaPath('look~p', 'recon', ID)).toBe(`/projects/look~p/audit?document=${ID}`);
  expect(areaPath('p', 'rules', ID)).toBe('/projects/p/rules');
});
