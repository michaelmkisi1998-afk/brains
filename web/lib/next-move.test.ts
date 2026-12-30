import { expect, test } from 'vitest';
import type { DocumentShown } from './documents';
import { nextMove } from './next-move';
import type { Comment } from './orders';
import type { Issue, Recon } from './recon';

const document = {
  id: 'd',
  title: 'Mine',
  parse_status: 'not_needed',
  source_file_id: null,
  created_at: '2026-01-01',
} as DocumentShown;
const checked = (...issues: Partial<Issue>[]) => ({ audit: { id: 'a' }, issues }) as Recon;
const bad = { id: 'i', title: 'No size', status: 'open', severity: 'critical' } as const;
const study = { components: [], links: [], gaps: [], out_of_date: [] };
const none = { documents: [document], recon: checked(), orders: [], study };
const open = { status: 'open' } as Comment;
const kind = (facts: Partial<Parameters<typeof nextMove>[1]>) =>
  nextMove('p', { ...none, ...facts })?.kind;

test('one move at a time, the most urgent first', () => {
  expect(kind({ documents: [] })).toBe('bring');
  expect(kind({ documents: [{ ...document, source_file_id: 'f' }] })).toBe('check');
  expect(kind({ recon: { audit: null, issues: [] } })).toBe('recon');
  expect(kind({ recon: checked(bad), orders: [open] })).toBe('critical');
  expect(kind({ recon: checked({ ...bad, status: 'resolved' }), orders: [open] })).toBe('orders');
  expect(kind({})).toBeUndefined();
});

test('a critical weak point is opened at once', () => {
  expect(nextMove('p', { ...none, recon: checked(bad) })).toMatchObject({
    says: 'A critical weak point is open: No size.',
    to: '/projects/p/audit?document=d&issue=i',
  });
});

test('a document that is still being read has nothing to check', () => {
  const queued = { ...document, parse_status: 'queued' } as DocumentShown;
  expect(kind({ documents: [queued], recon: undefined })).toBeUndefined();
});
