'use client';

import { useQueryClient } from '@tanstack/react-query';
import { useState } from 'react';
import { api, ask } from '@/lib/api';
import { words } from '@/lib/words';
import { Button, Titled } from './button';
import { CodeField } from './code-field';
import { type Errors, Problems, useSend } from './form';

const w = words.hq;

/** HQ asks for a new code when it is opened, and again half an hour later. */
export function Door() {
  const [code, setCode] = useState('');
  const store = useQueryClient();
  const form = useSend(
    () => (code.trim().length >= 6 ? ({} as Errors) : { code: words.missing.code }),
    async () => {
      await ask(api.POST('/api/v1/auth/two-step/enter', { body: { code } }));
      await store.invalidateQueries({ queryKey: ['me'] });
    },
  );
  return (
    <>
      <h1>{w.title}</h1>
      <p className="mb-8 text-dust">{w.line}</p>
      <form noValidate onSubmit={form.submit} className="max-w-sm">
        <h2 className="mb-4">
          <Titled of={w.code} />
        </h2>
        <Problems form={form} />
        <CodeField
          value={code}
          change={setCode}
          error={form.errors.code}
          hint={words.hints.recovery}
        />
        <Button type="submit" label={w.open} busy={form.busy} />
      </form>
    </>
  );
}
