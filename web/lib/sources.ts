import { api, ask } from './api';
import type { components } from './api-types';
import { words } from './words';

/** The sources of a project, and the claims in its text that lean on them. */

type S = components['schemas'];
export type Source = S['ReferenceShown'];
export type Library = S['Library'];
export type Details = S['Details'];
export type Author = S['Author'];
export type Work = S['Work'];
export type NoReply = S['NoReply'];
export type Region = NonNullable<Source['region']>;
export type Claims = S['Claims'];
export type Claim = S['ClaimShown'];
export type Says = S['SourceSays'];

const w = words.sources;
const SOURCES = '/api/v1/projects/{project_id}/references';
const ONE = `${SOURCES}/{reference_id}` as const;
const CLAIMS = '/api/v1/projects/{project_id}/documents/{document_id}/claims';

export const libraryKey = (project: string) => ['projects', project, 'references'] as const;
export const sourcePath = (project: string, id: string) =>
  `/projects/${project}/references?source=${id}`;

export function sourcesApi(project: string) {
  const path = { project_id: project };
  const at = (id: string) => ({ params: { path: { ...path, reference_id: id } } });
  const once = (key: string) => ({ params: { path, header: { 'Idempotency-Key': key } } });
  return {
    every: () => ask(api.GET(SOURCES, { params: { path } })),
    search: (about: string) =>
      ask(api.POST(`${SOURCES}/search`, { params: { path }, body: { about } })),
    add: (details: Details, key: string) =>
      ask(api.POST(SOURCES, { ...once(key), body: { details, objective_ids: [] } })),
    addList: (text: string, key: string) =>
      ask(api.POST(`${SOURCES}/written`, { ...once(key), body: { text } })),
    change: (id: string, body: S['ReferenceText'], version: number) =>
      ask(
        api.PUT(ONE, {
          params: { ...at(id).params, header: { 'If-Match': version } },
          body,
        }),
      ),
    remove: (id: string) => ask(api.DELETE(ONE, at(id))),
    check: (id: string) => ask(api.POST(`${ONE}/check`, at(id))),
    takeReal: (id: string) => ask(api.POST(`${ONE}/take-real`, at(id))),
    held: (id: string, file: string | null) =>
      ask(api.POST(`${ONE}/held`, { ...at(id), body: { file_id: file } })),
  };
}

export const claimsKey = (project: string, document: string) =>
  ['projects', project, 'claims', document] as const;
const about = (project: string, document: string) => ({
  params: { path: { project_id: project, document_id: document } },
});
export const showClaims = (project: string, document: string) =>
  ask(api.GET(CLAIMS, about(project, document)));
export const startClaims = (project: string, document: string) =>
  ask(api.POST(`${CLAIMS}/check`, about(project, document)));

// How a source is shown

const EMPTY: Details = {
  ...{ type: 'article', title: '', authors: [], editors: [], venue: '', venue_short: '' },
  ...{ volume: '', issue: '', pages: '', article_number: '', publisher: '', place: '' },
  ...{ number: '', label: '', event: '', event_place: '', doi: '', url: '' },
  ...{ year: null, month: null, day: null, last_day: null, edition: null, accessed: null },
};

/** Only what a source is, without what else the suppliers know about it. */
export const detailsOf = (from: Partial<Details> = {}): Details =>
  Object.fromEntries(
    Object.entries(EMPTY).map(([key, none]) => [key, from[key as keyof Details] ?? none]),
  ) as Details;

const nameOf = ({ given, family, suffix }: Author) =>
  [given, family, suffix].filter(Boolean).join(' ');

/** "Asha Komba and Peter Otieno", or the first three and how many more. */
export function peopleIn({ authors, editors }: Details): string {
  const names = (authors.length ? authors : editors).map(nameOf);
  if (!names.length) return w.noAuthor;
  if (names.length > 4) return w.andMore(names.slice(0, 3).join(', '), names.length - 3);
  return names.length < 2 ? names.join('') : `${names.slice(0, -1).join(', ')} and ${names.at(-1)}`;
}

/** "Asha Komba · 2020 · Nature 521(7553), 436-444". Only for finding a source, not for a list. */
export function lineOf(details: Details): string {
  const { year, venue, publisher, volume, issue, pages } = details;
  const where = [venue || publisher, `${volume}${issue && `(${issue})`}`].filter(Boolean).join(' ');
  return [
    peopleIn(details),
    year ? String(year) : w.noYear,
    [where, pages].filter(Boolean).join(', '),
  ]
    .filter(Boolean)
    .join(' · ');
}

export const doiLink = (doi: string) =>
  `https://doi.org/${encodeURIComponent(doi).replaceAll('%2F', '/')}`;
/** Only web addresses are ever made into a link. */
export const webLink = (url: string | null | undefined) =>
  /^https?:\/\//i.test(url ?? '') ? (url as string) : undefined;

export type Standing = 'verified' | 'yours' | 'not';
export const standingOf = ({ verification }: Source): Standing =>
  verification === 'verified' ? 'verified' : verification === 'user_provided' ? 'yours' : 'not';
/** Something a researcher should look at before resting a claim on it. */
export const needsLook = (source: Source) =>
  source.checking !== 'checking' && (standingOf(source) === 'not' || source.retracted === true);

export const isChecking = (library?: Library) =>
  !!library?.items.some((one) => one.checking === 'checking');

const flat = (text: string) => text.normalize('NFKD').replace(/\p{M}/gu, '').toLowerCase();

/** The sources with all of these words in their title, people, year, place or DOI. */
export function matching(sources: Source[], text: string): Source[] {
  const wanted = flat(text).split(/\s+/).filter(Boolean);
  if (!wanted.length) return sources;
  return sources.filter(({ details }) => {
    const { title, authors, editors, year, venue, publisher, doi } = details;
    const people = [...authors, ...editors].map(nameOf);
    const all = flat([title, ...people, year ?? '', venue, publisher, doi].join(' '));
    return wanted.every((word) => all.includes(word));
  });
}

/** The library has this very work, as far as its DOI tells. */
export const alreadyHere = (sources: Source[], { doi }: Details) =>
  doi ? sources.find((one) => one.details.doi.toLowerCase() === doi.toLowerCase()) : undefined;

// Claims

/** What stays beside a claim until it is put right. BRAINS says it. A retraction comes on top. */
export const warningsOf = ({ warning }: Says, source?: Source): string[] => [
  ...(source?.retracted ? [words.claims.retracted] : []),
  ...(warning ? [warning] : []),
];

export const toPutRight = (claim: Claim, sources: Map<string, Source>) =>
  claim.sources.some((says) => warningsOf(says, sources.get(says.reference_id)).length > 0);

/** Sentences that no check has seen: they are new, or their words changed since. */
export const unseen = ({ claims }: Claims, sources: Map<string, Source>) =>
  claims.filter((claim) =>
    claim.sources.some((says) => !says.verdict && sources.has(says.reference_id)),
  ).length;

export const wasChecked = ({ claims }: Claims) =>
  claims.some((claim) => claim.sources.some((says) => says.verdict));

export const byId = (library?: Library) =>
  new Map(library?.items.map((one) => [one.id, one] as const));
