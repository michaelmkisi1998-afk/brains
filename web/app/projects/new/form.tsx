'use client';

import { useQueryClient } from '@tanstack/react-query';
import { useRouter } from 'next/navigation';
import { useRef, useState } from 'react';
import { Button } from '@/components/button';
import { Choice, type Errors, Field, Problems, useSend } from '@/components/form';
import { Frame } from '@/components/frame';
import { api, ask, type NewProject } from '@/lib/api';
import { words } from '@/lib/words';

type Point = NewProject['starting_point'];
const { points, groups } = words.launch;
const GROUPS: [string, Point[]][] = [
  [groups.writing, ['topic', 'chapter_1', 'chapter_2', 'chapter_3', 'assembly']],
  [groups.collecting, ['instrument', 'fieldwork']],
  [groups.results, ['data_cleaning', 'quantitative', 'qualitative', 'chapter_4', 'chapter_5']],
];

export function Launch({ start }: { start: string }) {
  return (
    <Frame>{() => <Questions first={start in points ? (start as Point) : undefined} />}</Frame>
  );
}

function Questions({ first }: { first?: Point }) {
  const [title, setTitle] = useState('');
  const [level, setLevel] = useState('');
  const [start, setStart] = useState(first);
  const [language, setLanguage] = useState('en');
  // Sent with every try, so pressing twice or losing the connection makes one project.
  const key = useRef({ body: '', id: '' });
  const router = useRouter();
  const store = useQueryClient();
  const form = useSend(
    () => {
      const errors: Errors = {};
      if (!title.trim()) errors.title = words.missing.title;
      if (!start) errors.topic = words.missing.start;
      return errors;
    },
    async () => {
      const body = {
        title,
        starting_point: start,
        qualification_level: level || null,
        language,
      } as NewProject;
      const text = JSON.stringify(body);
      if (key.current.body !== text) key.current = { body: text, id: crypto.randomUUID() };
      const params = { header: { 'idempotency-key': key.current.id } };
      const project = await ask(api.POST('/api/v1/projects', { body, params }));
      await store.invalidateQueries({ queryKey: ['projects'] });
      router.push(`/projects/${project.id}`);
    },
  );
  return (
    <form noValidate onSubmit={form.submit} className="max-w-2xl">
      <h1>{words.launch.title}</h1>
      <p className="mb-6 text-dust">{words.launch.line}</p>
      <Problems form={form} />
      <Field
        id="title"
        label={words.launch.name}
        maxLength={500}
        value={title}
        onChange={(e) => setTitle(e.target.value)}
        onBlur={form.recheck}
        error={form.errors.title}
      />
      <Choice
        id="level"
        label={
          <>
            <span className="font-semibold">{words.launch.level}</span>
            <span className="text-small text-dust"> · {words.optional}</span>
          </>
        }
        empty={words.launch.noLevel}
        options={words.launch.levels}
        value={level}
        onChange={(e) => setLevel(e.target.value)}
      />
      <fieldset
        className="mb-4"
        aria-describedby={form.errors.topic ? 'start-hint start-error' : 'start-hint'}
      >
        <legend className="font-semibold">{words.launch.start}</legend>
        <p id="start-hint" className="text-small text-dust">
          {words.launch.startHint}
        </p>
        {form.errors.topic && (
          <p id="start-error" className="text-small text-alert">
            <span aria-hidden="true">▲ </span>
            {form.errors.topic}
          </p>
        )}
        <div className="mt-2 grid gap-x-6 gap-y-4 md:grid-cols-2">
          {GROUPS.map(([group, list]) => (
            <div key={group}>
              <p className="font-label text-label font-semibold text-dust">{group}</p>
              {list.map((point) => (
                <label
                  key={point}
                  className="flex min-h-12 cursor-pointer items-center gap-3 border-l-[3px] border-transparent px-3 has-checked:border-brass has-checked:bg-raised hover:bg-panel"
                >
                  <input
                    type="radio"
                    id={point}
                    name="start"
                    className="size-5 shrink-0 accent-brass"
                    checked={start === point}
                    onChange={() => setStart(point)}
                  />
                  {points[point]}
                </label>
              ))}
            </div>
          ))}
        </div>
      </fieldset>
      <Choice
        id="language"
        label={<span className="font-semibold">{words.launch.language}</span>}
        options={words.launch.languages}
        value={language}
        onChange={(e) => setLanguage(e.target.value)}
      />
      <Button type="submit" label={words.launch.button} busy={form.busy} className="mt-2" />
    </form>
  );
}
