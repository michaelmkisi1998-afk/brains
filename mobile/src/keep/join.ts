import { call, Refusal, unknownAnswer } from './call';
import type { Phone } from './ports';
import type { Store } from './store';

/** Codes that were asked for, each with the secret that this phone made for it. */
const ASKED = 'joining';
type Asked = { code: string; secret: string };

export const tokenOf = (seat: string) => `token.${seat}`;

const asked = async ({ safe }: Phone): Promise<Asked[]> =>
  JSON.parse((await safe.get(ASKED)) ?? '[]');

/** A code whose answer never came. Asking again with it is safe. */
export const unfinished = async (phone: Phone): Promise<string | undefined> =>
  (await asked(phone)).at(-1)?.code;

/**
 * Turns a code into a place in a study.
 *
 * The secret is saved before anything is asked. If the answer is lost, the same code with the same
 * secret gives the same token again. It is forgotten only after the study is saved.
 */
export async function join(phone: Phone, store: Store, typed: string): Promise<void> {
  const { safe, ciphers, network, version } = phone;
  const code = typed.toUpperCase().replace(/[\s-]/g, '');
  const others = (await asked(phone)).filter((one) => one.code !== code);
  const mine = (await asked(phone)).find((one) => one.code === code) ?? {
    code,
    secret: ciphers.random(32),
  };
  const kept = JSON.stringify([...others, mine]);
  await safe.set(ASKED, kept);
  if ((await safe.get(ASKED)) !== kept) throw new Error('The phone could not save the secret');
  const forget = () => safe.set(ASKED, JSON.stringify(others));
  const { body } = await call(network, 'POST', '/join', undefined, {
    ...{ code, phone_secret: mine.secret, platform: 'android', app_version: version },
  }).catch(async (error) => {
    // A code that answers this, also with the right secret, never works again.
    if (error instanceof Refusal && error.trouble.type === 'code_not_valid') await forget();
    throw error;
  });
  const { token, operator_id: id, operator_name: name, study } = body;
  if (![token, id, name, study].every((one) => typeof one === 'string')) throw unknownAnswer(200);
  await safe.set(tokenOf(id as string), token as string);
  await store.join(id as string, name as string, study as string);
  await forget();
}
