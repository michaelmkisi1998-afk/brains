'use client';

import { useQuery, useQueryClient } from '@tanstack/react-query';
import Link from 'next/link';
import { useState } from 'react';
import { Button, Titled } from '@/components/button';
import { type Errors, Field, Problems, useSend } from '@/components/form';
import { Fault, Loading } from '@/components/states';
import { addSchool, booksKey, everyBook } from '@/lib/rulebook';
import { showTime, words } from '@/lib/words';
import { Head, useSaid } from '../parts';

const w = words.rulebook;

export function Rulebook() {
  const { say, shown } = useSaid();
  const [adding, setAdding] = useState(false);
  const { data, error, refetch } = useQuery({ queryKey: booksKey, queryFn: everyBook });
  return (
    <>
      <Head of="/admin/rulebook">{w.line}</Head>
      {shown}
      {!data ? (
        error ? (
          <Fault error={error} again={refetch} />
        ) : (
          <Loading />
        )
      ) : (
        <>
          <ul className="border-t border-raised">
            {data.items.map(({ school, version, published_at, has_draft }) => (
              <li key={school?.id ?? 'common'} className="border-b border-raised">
                <Link
                  href={`/admin/rulebook/${school?.id ?? 'common'}`}
                  className="flex min-h-12 flex-col justify-center px-3 py-2"
                >
                  {school ? `${school.short_name}: ${school.name}` : w.common}
                  <span className="text-small text-dust">
                    {version && published_at
                      ? `${w.version(version)} · ${showTime(published_at)}`
                      : w.noVersion}
                    {has_draft && ` · ${w.hasDraft}`}
                  </span>
                </Link>
              </li>
            ))}
          </ul>
          {adding ? (
            <NewSchool close={() => setAdding(false)} done={(name) => say(w.added(name))} />
          ) : (
            <Button
              label={w.addSchool}
              kind="quiet"
              className="mt-4"
              onClick={() => setAdding(true)}
            />
          )}
        </>
      )}
    </>
  );
}

function NewSchool({ close, done }: { close: () => void; done: (name: string) => void }) {
  const [name, setName] = useState('');
  const [short, setShort] = useState('');
  const [country, setCountry] = useState('TZ');
  const store = useQueryClient();
  const form = useSend(
    (): Errors => ({
      ...(name.trim().length >= 3 ? {} : { 'school-name': w.noName }),
      ...(short.trim().length >= 2 ? {} : { 'school-short': w.noShort }),
      ...(/^[A-Za-z]{2}$/.test(country.trim()) ? {} : { 'school-country': w.noCountry }),
    }),
    async () => {
      const made = await addSchool({
        name: name.trim(),
        short_name: short.trim(),
        country: country.trim().toUpperCase(),
      });
      await store.invalidateQueries({ queryKey: booksKey });
      close();
      done(made.school?.name ?? name.trim());
    },
  );
  return (
    <form
      noValidate
      onSubmit={form.submit}
      aria-label={w.addSchool.join(', ')}
      className="mt-6 max-w-2xl border-t-[3px] border-brass bg-panel p-4 sm:p-6"
    >
      <h2 className="mb-3">
        <Titled of={w.addSchool} />
      </h2>
      <Problems form={form} />
      <Field
        id="school-name"
        label={w.name}
        maxLength={200}
        autoComplete="off"
        autoFocus
        value={name}
        onChange={(e) => setName(e.target.value)}
        error={form.errors['school-name']}
      />
      <Field
        id="school-short"
        label={w.short}
        hint={w.shortHint}
        maxLength={20}
        autoComplete="off"
        value={short}
        onChange={(e) => setShort(e.target.value)}
        error={form.errors['school-short']}
      />
      <Field
        id="school-country"
        label={w.country}
        hint={w.countryHint}
        maxLength={2}
        autoComplete="off"
        value={country}
        onChange={(e) => setCountry(e.target.value)}
        error={form.errors['school-country']}
      />
      <div className="flex flex-wrap gap-2">
        <Button type="submit" label={w.add} busy={form.busy} />
        <Button kind="quiet" label={w.cancel} onClick={close} />
      </div>
    </form>
  );
}
