import createClient from 'openapi-fetch';
import type { components, paths } from './api-types';
import { words } from './words';

export type Me = components['schemas']['Me'];
export type SignInResult = components['schemas']['SignInResult'];
export type Project = components['schemas']['ProjectShown'];
export type NewProject = components['schemas']['NewProject'];
export type LoginRecord = components['schemas']['LoginRecord'];

export const api = createClient<paths>({ baseUrl: '' });

/** Something the server refused, or a lost connection, in words a person can use. */
export class Refusal extends Error {
  constructor(
    readonly type: string,
    readonly status: number,
    readonly title: string,
    readonly detail: string,
    readonly code: string,
  ) {
    super(title);
  }
}

/** Gives the answer, or throws a Refusal. Every call to the API goes through here. */
export async function ask<T>(
  call: Promise<{ data?: T; error?: unknown; response: Response }>,
): Promise<T> {
  let got: Awaited<typeof call>;
  try {
    got = await call;
  } catch {
    throw new Refusal('offline', 0, words.errors.title, words.errors.offline, '');
  }
  if (got.response.ok) return got.data as T;
  const p = (typeof got.error === 'object' ? got.error : {}) as Record<string, unknown>;
  const text = (key: string) => (typeof p?.[key] === 'string' ? (p[key] as string) : '');
  throw new Refusal(
    text('type') || 'our_fault',
    got.response.status,
    text('title') || words.errors.title,
    // An answer without words did not come from BRAINS itself, so its server is not there.
    [text('detail'), text('action') || words.errors.todo[text('type')]].filter(Boolean).join(' ') ||
      (text('title') ? '' : words.errors.silent),
    got.response.status >= 500 ? text('request_id') : '',
  );
}
