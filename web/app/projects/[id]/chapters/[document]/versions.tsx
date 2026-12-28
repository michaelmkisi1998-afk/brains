'use client';

import { useQuery } from '@tanstack/react-query';
import { useState } from 'react';
import { Button } from '@/components/button';
import { Field, Problems, useSend } from '@/components/form';
import { Fault, Loading } from '@/components/states';
import { Refusal } from '@/lib/api';
import { type DocumentApi, documentKey, type Version } from '@/lib/documents';
import { showTime, words } from '@/lib/words';
import type { Savers } from './use-savers';

const w = words.versions;

/** Saved versions: make one, and choose one to look at. */
export function Versions({
  project,
  document,
  savers,
  calls,
  refresh,
  say,
  look,
  quiet,
}: {
  project: string;
  document: string;
  savers: Savers;
  calls: DocumentApi;
  refresh: () => Promise<void>;
  say: (text: string) => void;
  look: (version: Version) => void;
  /** Something else on the page is the main action now. */
  quiet: boolean;
}) {
  const [name, setName] = useState('');
  const form = useSend(
    () => ({}),
    async () => {
      if (!(await savers.saveAll())) throw new Refusal('', 409, w.unsent, '', '');
      const { number } = await calls.saveVersion(name.trim() || null);
      setName('');
      await refresh();
      say(w.saved(number));
    },
  );
  return (
    <aside aria-label={w.title.join(', ')} className="min-w-0 lg:col-span-2 xl:col-span-1">
      <details open className="group">
        <summary className="flex min-h-12 cursor-pointer items-center gap-2">
          <span aria-hidden="true" className="group-open:rotate-90">
            ▸
          </span>
          <span>
            <span className="font-label text-label font-semibold uppercase">{w.title[0]}</span>
            <span className="text-small text-dust"> · {w.title[1]}</span>
          </span>
        </summary>
        <p className="mb-3 text-small text-dust">{w.help}</p>
        <form noValidate onSubmit={form.submit}>
          <Problems form={form} />
          <Field
            id="version-name"
            label={w.name}
            plain={words.optional}
            hint={w.nameHint}
            maxLength={200}
            value={name}
            onChange={(e) => setName(e.target.value)}
          />
          <Button type="submit" label={w.save} kind={quiet ? 'quiet' : 'main'} busy={form.busy} />
        </form>
        <VersionList project={project} document={document} calls={calls} look={look} />
      </details>
    </aside>
  );
}

/** Newest first. Each can be looked at. */
export function VersionList({
  project,
  document,
  calls,
  look,
}: {
  project: string;
  document: string;
  calls: DocumentApi;
  look: (version: Version) => void;
}) {
  const { data, error, refetch } = useQuery({
    queryKey: [...documentKey(project, document), 'versions'],
    queryFn: calls.versions,
  });
  return (
    <>
      {error ? <Fault error={error} again={refetch} /> : !data && <Loading />}
      <ol className="mt-4 max-h-96 overflow-y-auto border-t border-raised">
        {data?.map((version) => (
          <li
            key={version.id}
            className="flex items-center justify-between gap-3 border-b border-raised py-2"
          >
            <span className="min-w-0">
              <span className="font-semibold">{w.number(version.number)}</span>
              {version.label && <span className="block">{version.label}</span>}
              <span className="block text-small text-dust">{showTime(version.created_at)}</span>
            </span>
            <Button
              label={w.look}
              kind="quiet"
              aria-label={`${w.look}: ${w.number(version.number)}`}
              onClick={() => look(version)}
            />
          </li>
        ))}
      </ol>
    </>
  );
}
