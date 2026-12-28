'use client';

import { useQueryClient } from '@tanstack/react-query';
import Link from 'next/link';
import { useRouter } from 'next/navigation';
import { useState } from 'react';
import { Button } from '@/components/button';
import { Choice, type Errors, Field, Problems, useSend } from '@/components/form';
import { Frame } from '@/components/frame';
import { editorPath, type Kind, makeDocument } from '@/lib/documents';
import { sameKey } from '@/lib/repeat';
import { words } from '@/lib/words';

export function Empty({ project }: { project: string }) {
  return (
    <Frame>
      {() => (
        <>
          <p className="mb-2">
            <Link href={`/projects/${project}`}>{words.project.briefing[1]}</Link>
          </p>
          <h1>{words.start.title}</h1>
          <p className="mb-6 text-dust">{words.start.line}</p>
          <Questions project={project} />
        </>
      )}
    </Frame>
  );
}

function Questions({ project }: { project: string }) {
  const [title, setTitle] = useState('');
  const [kind, setKind] = useState<Kind>('proposal');
  const router = useRouter();
  const store = useQueryClient();
  const [keyFor] = useState(sameKey);
  const form = useSend(
    () => (title.trim() ? ({} as Errors) : { title: words.upload.noTitle }),
    async () => {
      const made = await makeDocument(project, kind, title, null, keyFor(kind, title));
      await store.invalidateQueries({ queryKey: ['projects', project, 'documents'] });
      router.push(editorPath(project, made.id));
    },
  );
  return (
    <form noValidate onSubmit={form.submit} className="max-w-2xl">
      <Problems form={form} />
      <Field
        id="title"
        label={words.upload.name}
        maxLength={500}
        value={title}
        onChange={(e) => setTitle(e.target.value)}
        onBlur={form.recheck}
        error={form.errors.title}
      />
      <Choice
        id="kind"
        label={<span className="font-semibold">{words.upload.kind}</span>}
        options={words.kinds}
        value={kind}
        onChange={(e) => setKind(e.target.value as Kind)}
      />
      <Button type="submit" label={words.start.button} busy={form.busy} />
    </form>
  );
}
