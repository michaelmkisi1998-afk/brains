/**
 * A small stand-in for the server, with the answers of api/modules/fieldwork. It keeps what it got,
 * so that a test can look for what is missing or there twice.
 */
import { createHash } from 'node:crypto';
import type { Fields } from './call';
import type { Network, Reply } from './ports';
import type { Definition } from './record';

const sha = (data: string | Uint8Array) => createHash('sha256').update(data).digest('hex');
type Media = { question_key: string; sha256: string; state: string; reason: string | null };
type Sent = { id: string; sha256: string; text: string };
/** The fields of every request, of which each has its own. */
type Body = { [name: string]: string } & { records: Sent[]; code: string; phone_secret: string };
type Kept = { text: string; sha256: string; media: Media[]; times: number };

export const FORM = '11111111-1111-4111-8111-111111111111';
export const HOUSE = {
  languages: ['en', 'sw'],
  requires_consent: true,
  consent_text: { en: 'May I ask you?', sw: 'Naomba kukuuliza?' },
  sections: [
    {
      title: { en: 'Home', sw: 'Nyumbani' },
      questions: [
        {
          key: 'village',
          type: 'short_text',
          label: { en: 'Which village?', sw: 'Kijiji gani?' },
          required: true,
        },
        { key: 'picture', type: 'image', label: { en: 'The house', sw: 'Nyumba' } },
        {
          ...{ key: 'people', type: 'repeat_group', label: { en: 'People', sw: 'Watu' } },
          questions: [
            { key: 'called', type: 'short_text', label: { en: 'Name', sw: 'Jina' } },
            { key: 'face', type: 'image', label: { en: 'Face', sw: 'Uso' } },
          ],
        },
      ],
    },
  ],
} as unknown as Definition;

export const LIMITS = {
  ...{ records: 50, record_bytes: 400 * 1024, batch_bytes: 1024 * 1024 },
  ...{ media_bytes: 50 * 1024 * 1024, group_rows: 200, group_answers: 20_000, record_files: 500 },
};

export class Base implements Network {
  readonly codes = new Map([
    ['ABCDE23456', { operator: 'operator-1', study: 'Water in Bahi' }],
    ['FGHJK23456', { operator: 'operator-2', study: 'Wells in Kondoa' }],
  ]);
  readonly tokens = new Map<string, string>();
  /** By the ID that the phone gave, every text that came with it. */
  readonly records = new Map<string, Kept[]>();
  readonly stored = new Map<string, Uint8Array>();
  readonly asked: string[] = [];
  me: Fields = {
    ...{ state: 'active', send_until: null, maintenance: '', limits: LIMITS },
    forms: [{ id: FORM, title: 'House', number: 1, checksum: 'one', target: 30, open: true }],
  };
  /** Answers in place of the real one, by path. */
  readonly instead = new Map<string, (body: Fields) => Partial<Reply> | undefined>();
  /** The connection breaks at this request, before or after the server did it. */
  lost?: { at: number; after: boolean };

  private async line<T>(name: string, work: () => T): Promise<T> {
    this.asked.push(name);
    const now = this.lost?.at === this.asked.length;
    if (now && !this.lost?.after) throw new Error('No network');
    const done = work();
    if (now) throw new Error('No network');
    return done;
  }

  ask(method: string, path: string, token?: string, body?: string): Promise<Reply> {
    return this.line(`${method} ${path}`, () => {
      const got = body ? JSON.parse(body) : {};
      const usual = { wait: null, date: new Date().toUTCString() };
      const other = this.instead.get(path)?.(got);
      if (other) return { ...usual, status: 200, body: undefined, ...other };
      const [status, answer] = this.answer(path, token, got);
      return { ...usual, status, body: answer };
    });
  }

  put(url: string, bytes: Uint8Array): Promise<number> {
    return this.line('PUT', () => {
      this.stored.set(url, bytes);
      return 200;
    });
  }

  private answer(path: string, token: string | undefined, body: Body): [number, Fields] {
    if (path === '/join') return this.join(body);
    if (!token || !this.tokens.has(token)) return [401, { type: 'signed_out', title: 'No' }];
    if (path === '/me') {
      const place = this.codes.get(this.tokens.get(token) ?? '');
      const who = { operator_id: place?.operator, operator_name: 'Juma', study: place?.study };
      return [200, { ...who, ...this.me }];
    }
    if (path === `/forms/${FORM}`) return [200, { checksum: 'one', definition: HOUSE }];
    if (path === '/records') return [200, { results: body.records.map((r: Sent) => this.take(r)) }];
    if (path === '/records/standing')
      return [
        200,
        {
          results: body.records.map(({ id, sha256 }: Sent) => {
            const kept = this.find(id, sha256);
            // The virus check is done by the time that anyone asks again.
            for (const one of kept?.media ?? [])
              if (one.state === 'checking') one.state = 'arrived';
            return { saved: !!kept, ...this.standing(id, sha256, kept) };
          }),
        },
      ];
    const kept = this.find(body.record_id ?? '', body.record_sha256 ?? '');
    const one = kept?.media.find(
      (m) => m.question_key === body.question_key && m.sha256 === body.sha256,
    );
    if (!one) return [404, { type: 'media_unknown', title: 'No saved record names this file' }];
    const url = `https://store/${body.record_id}/${body.question_key}/${body.sha256}`;
    if (path === '/media/confirm' && one.state === 'needed') {
      const bytes = this.stored.get(url);
      if (bytes) one.state = sha(bytes) === one.sha256 ? 'checking' : 'refused';
    }
    const upload = path === '/media' && one.state === 'needed' ? { url } : null;
    const complete = kept?.media.every((m) => m.state === 'arrived');
    return [200, { ...one, upload, complete }];
  }

  private join({ code, phone_secret }: { code: string; phone_secret: string }): [number, Fields] {
    const place = this.codes.get(code);
    const token = sha(`${code}:${phone_secret}`);
    const used = [...this.tokens.values()].includes(code);
    if (!place || (used && !this.tokens.has(token)))
      return [410, { type: 'code_not_valid', title: 'This code does not work' }];
    this.tokens.set(token, code);
    return [200, { token, operator_id: place.operator, operator_name: 'Juma', study: place.study }];
  }

  find = (id: string, sha256: string) => this.records.get(id)?.find((r) => r.sha256 === sha256);

  private standing = (id: string, sha256: string, kept?: Kept) => ({
    ...{ id, sha256, media: structuredClone(kept?.media ?? []) },
    complete: !!kept?.media.every((m) => m.state === 'arrived'),
  });

  private take({ id, sha256, text }: Sent): Fields {
    if (sha(text) !== sha256)
      return { ...this.standing(id, sha256), status: 'refused', reason: 'damaged' };
    const copies = this.records.get(id) ?? [];
    let kept = this.find(id, sha256);
    const status = kept ? 'already_saved' : copies.length ? 'conflict' : 'accepted';
    if (!kept) {
      const { answers } = JSON.parse(text);
      const named: [string, unknown][] = [['picture', answers.picture]];
      for (const row of answers.people ?? []) named.push(['face', row.face]);
      const media = named
        .filter(([, value]) => value)
        .map(([question_key, value]) => ({
          ...{ question_key, sha256: String(value), state: 'needed', reason: null },
        }));
      kept = { text, sha256, media, times: 0 };
      this.records.set(id, [...copies, kept]);
    }
    kept.times += 1;
    return { ...this.standing(id, sha256, kept), status, marked: false };
  }
}
