import type { Network, Reply } from './ports';
import type { Trouble } from './store';

/** No connection, or it was lost before the answer came. Nobody knows if the server did it. */
export class Offline extends Error {}

/** The server said no, or something that this version of the app does not understand. */
export class Refusal extends Error {
  constructor(
    readonly status: number,
    readonly trouble: Trouble,
    readonly wait: number | null = null,
  ) {
    super(trouble.type);
  }
}

export type Fields = { [name: string]: unknown };
export const isFields = (value: unknown): value is Fields =>
  typeof value === 'object' && value !== null && !Array.isArray(value);

export const unknownAnswer = (status: number) =>
  new Refusal(status, { type: 'unknown', title: '', detail: '', action: '' });

/** `date` is the server's clock. */
export async function call(
  network: Network,
  method: 'GET' | 'POST',
  path: string,
  token?: string,
  body?: unknown,
): Promise<{ body: Fields; date: string | null }> {
  let reply: Reply;
  try {
    reply = await network.ask(
      method,
      path,
      token,
      body === undefined ? undefined : JSON.stringify(body),
    );
  } catch {
    throw new Offline();
  }
  const found = reply.body;
  if (reply.status >= 200 && reply.status < 300 && isFields(found))
    return { body: found, date: reply.date };
  if (!isFields(found) || typeof found.type !== 'string') throw unknownAnswer(reply.status);
  const text = (name: string) => (typeof found[name] === 'string' ? (found[name] as string) : '');
  const says = { title: text('title'), detail: text('detail'), action: text('action') };
  throw new Refusal(reply.status, { type: found.type, ...says }, reply.wait);
}
