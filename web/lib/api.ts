import createClient from 'openapi-fetch';
import type { components, paths } from './api-types';
import { isLook, served } from './look';
import { words } from './words';

export type Me = components['schemas']['Me'];
export type SignInResult = components['schemas']['SignInResult'];
export type Project = components['schemas']['ProjectShown'];
export type NewProject = components['schemas']['NewProject'];
export type LoginRecord = components['schemas']['LoginRecord'];

export const api = createClient<paths>({ baseUrl: '' });
api.use({
  onRequest({ request, params }) {
    if (!isLook(params.path?.project_id as string | undefined)) return undefined;
    // The server refuses it too. Here it never leaves the page.
    if (request.method !== 'GET') {
      return Response.json(
        { type: 'look_only', title: words.looking.bar, detail: words.looking.writes },
        { status: 405 },
      );
    }
    const to = new URL(request.url);
    to.pathname = served(to.pathname);
    return new Request(to, request);
  },
});

/** Tells the page about refusals that change more than the part that asked. */
export const refusals = new EventTarget();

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

  /** All of it in one line. */
  get inFull() {
    return `${ended(this.title)} ${this.detail}`.trim();
  }
}

/** What HQ turned off itself. Asking again at once does not help. */
export const MEANT = new Set(['switched_off', 'maintenance']);

/** A reason that an admin typed may end without a full stop, and more words follow it. */
const ended = (text: string) => (/[\p{L}\p{N}]$/u.test(text) ? `${text}.` : text);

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
  if (text('type')) refusals.dispatchEvent(new Event(text('type')));
  throw new Refusal(
    text('type') || (text('title') ? 'our_fault' : 'no_answer'),
    got.response.status,
    text('title') || words.errors.title,
    // An answer without words did not come from BRAINS itself, so its server is not there.
    [ended(text('detail')), text('action') || words.errors.todo[text('type')]]
      .filter(Boolean)
      .join(' ') || (text('title') ? '' : words.errors.silent),
    // Something that HQ switched off is no fault, so there is no code to report.
    got.response.status >= 500 && !MEANT.has(text('type')) ? text('request_id') : '',
  );
}
