'use client';

import { useQuery } from '@tanstack/react-query';
import Link from 'next/link';
import { Titled } from '@/components/button';
import { Frame } from '@/components/frame';
import { Fault, isMissing, Loading, Missing } from '@/components/states';
import { formKey, formPath, formsApi } from '@/lib/forms';
import { studyApi, studyKey } from '@/lib/research';
import { showTime, words } from '@/lib/words';
import { Preview } from '../../preview';
import { Reading } from '../../reading';

const w = words.forms;

export function VersionPage(props: { project: string; form: string; number: number }) {
  return <Frame wide>{() => <Desk {...props} />}</Frame>;
}

/** One published version, to read and to try. Nothing on this page can change it. */
function Desk({ project, form, number }: { project: string; form: string; number: number }) {
  const calls = formsApi(project);
  const shown = useQuery({
    queryKey: [...formKey(project, form), 'shown'],
    queryFn: () => calls.show(form),
  });
  const version = useQuery({
    queryKey: [...formKey(project, form), 'version', number],
    queryFn: () => calls.published(form, number),
    staleTime: Number.POSITIVE_INFINITY, // It never changes.
  });
  const study = useQuery({ queryKey: studyKey(project), queryFn: studyApi(project).show });
  const error = version.error ?? shown.error ?? study.error;
  if (isMissing(error)) return <Missing back={formPath(project, form)} label={w.check.back} />;
  if (!shown.data || !version.data || !study.data) {
    const again = () => Promise.all([version.refetch(), shown.refetch(), study.refetch()]);
    return error ? <Fault error={error} again={again} /> : <Loading />;
  }
  const { title } = shown.data;
  const { definition, serves, published_at, checksum } = version.data;
  return (
    <>
      <Link href={formPath(project, form)} className="inline-flex min-h-11 items-center">
        {w.check.back}
      </Link>
      <h1>{title}</h1>
      <p className="mb-4">
        <span aria-hidden="true" className="text-clear">
          ●{' '}
        </span>
        {w.version(number)}. {w.publishedOn(showTime(published_at))}. {w.never}
      </p>
      <div className="grid gap-8 lg:grid-cols-[minmax(0,1fr)_22rem]">
        <section aria-labelledby="reading" className="min-w-0">
          <h2 id="reading">{w.reading.title}</h2>
          <Reading definition={definition} serves={serves} parts={study.data.components} />
          <details className="mt-6">
            <summary className="flex min-h-12 w-fit cursor-pointer items-center text-small text-intel underline">
              {w.seal}
            </summary>
            <p className="max-w-prose text-small">{w.sealHelp}</p>
            <p className="wrap-anywhere text-small text-dust">{checksum}</p>
          </details>
        </section>
        <section aria-labelledby="field-view" className="min-w-0">
          <h2 id="field-view" className="mb-2">
            <Titled of={w.areas.preview} />
          </h2>
          <Preview form={{ title, definition }} />
        </section>
      </div>
    </>
  );
}
