'use client';

import { useRouter } from 'next/navigation';
import { useEffect, useRef, useState } from 'react';
import { Button, Titled } from '@/components/button';
import { type Errors, Field, Problems, useSend } from '@/components/form';
import { type FormKind, formPath, formsApi } from '@/lib/forms';
import { sameKey } from '@/lib/repeat';
import { words } from '@/lib/words';

const w = words.forms;
const KINDS = Object.keys(w.kinds) as FormKind[];
const STARTS = ['usual', 'empty'] as const;

/** Which kind of form, its name, and what it begins with. */
export function NewForm({ project, close }: { project: string; close: () => void }) {
  const router = useRouter();
  const [kind, setKind] = useState<FormKind>('questionnaire');
  const [title, setTitle] = useState('');
  const [start, setStart] = useState<(typeof STARTS)[number]>('usual');
  const [keyFor] = useState(sameKey);
  const head = useRef<HTMLHeadingElement>(null);
  useEffect(() => head.current?.focus(), []);
  const form = useSend(
    (): Errors => (title.trim() ? {} : { 'form-title': w.noTitle }),
    async () => {
      const body = { kind, title: title.trim(), starter: start === 'usual' };
      const made = await formsApi(project).make(body, keyFor(body));
      router.push(formPath(project, made.id));
    },
  );
  return (
    <form
      noValidate
      onSubmit={form.submit}
      aria-labelledby="new-form"
      className="mb-6 max-w-2xl border-t-[3px] border-brass bg-panel p-4 sm:p-6"
    >
      <h2 id="new-form" ref={head} tabIndex={-1} className="mb-4 outline-none">
        <Titled of={w.make} />
      </h2>
      <Problems form={form} />
      <Pick name="kind" legend={w.kind} from={KINDS} words={w.kinds} value={kind} pick={setKind} />
      <Field
        id="form-title"
        label={w.title}
        hint={w.titleHint}
        maxLength={500}
        autoComplete="off"
        value={title}
        onChange={(e) => setTitle(e.target.value)}
        error={form.errors['form-title']}
      />
      <Pick
        name="start"
        legend={w.start}
        from={STARTS}
        words={w.starts}
        value={start}
        pick={setStart}
      />
      <div className="flex flex-wrap gap-2">
        <Button kind="quiet" label={w.cancel} data-sound="back" onClick={close} />
        <Button type="submit" label={w.makeGo} busy={form.busy} />
      </div>
    </form>
  );
}

function Pick<T extends string>({
  name,
  legend,
  from,
  words: says,
  value,
  pick,
}: {
  name: string;
  legend: string;
  from: readonly T[];
  words: Record<T, readonly [string, string]>;
  value: T;
  pick: (one: T) => void;
}) {
  return (
    <fieldset className="mb-4 min-w-0">
      <legend className="mb-1 font-semibold">{legend}</legend>
      {from.map((one) => (
        <label key={one} className="flex min-h-12 cursor-pointer items-center gap-3 py-1">
          <input
            type="radio"
            name={name}
            checked={value === one}
            onChange={() => pick(one)}
            className="size-5 shrink-0 accent-brass"
          />
          <span>
            {says[one][0]}
            <span className="block text-small text-dust">{says[one][1]}</span>
          </span>
        </label>
      ))}
    </fieldset>
  );
}
