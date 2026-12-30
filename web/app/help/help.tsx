'use client';

import { useQuery, useQueryClient } from '@tanstack/react-query';
import { useState } from 'react';
import { Button, Titled } from '@/components/button';
import { Area, type Errors, Problems, useSend } from '@/components/form';
import { Frame } from '@/components/frame';
import { Fault, Loading } from '@/components/states';
import { api, ask } from '@/lib/api';
import { showTime, words } from '@/lib/words';

const w = words.help;
const KEY = ['help'];

export function Help() {
  return (
    <Frame>
      {() => (
        <div className="max-w-2xl">
          <h1>{w.title}</h1>
          <p className="mb-6 text-dust">{w.line}</p>
          <AskUs />
          <Yours />
        </div>
      )}
    </Frame>
  );
}

function AskUs() {
  const [message, setMessage] = useState('');
  const [sent, setSent] = useState(false);
  const store = useQueryClient();
  const form = useSend(
    () => (message.trim() ? ({} as Errors) : { message: w.none }),
    async () => {
      setSent(false);
      store.setQueryData(KEY, await ask(api.POST('/api/v1/support', { body: { message } })));
      setMessage('');
      setSent(true);
    },
  );
  return (
    <form noValidate onSubmit={form.submit}>
      <Problems form={form} />
      <Area
        id="message"
        label={w.ask}
        hint={w.hint}
        maxLength={5000}
        rows={5}
        value={message}
        onChange={(e) => setMessage(e.target.value)}
        error={form.errors.message}
      />
      <Button type="submit" label={w.send} busy={form.busy} />
      <p role="status" className="mt-3">
        {sent && w.sent}
      </p>
    </form>
  );
}

function Yours() {
  const { data, error, refetch } = useQuery({
    queryKey: KEY,
    queryFn: () => ask(api.GET('/api/v1/support')),
  });
  return (
    <section className="mt-10 border-t border-raised pt-6">
      <h2>
        <Titled of={w.yours} />
      </h2>
      {error ? <Fault error={error} again={refetch} /> : !data && <Loading />}
      {data?.items.length === 0 && <p className="mt-2 text-dust">{w.noneYet}</p>}
      <ul>
        {data?.items.map((one) => (
          <li key={one.id} className="mt-4 bg-panel p-4">
            <p className="text-small text-dust">
              {w.you}, {showTime(one.created_at)}
            </p>
            <p className="whitespace-pre-line">{one.message}</p>
            {one.answer ? (
              <div className="mt-3 border-l-[3px] border-clear pl-3">
                <p className="text-small text-dust">{w.answer}</p>
                <p className="whitespace-pre-line">{one.answer}</p>
              </div>
            ) : (
              <p className="mt-3 text-small text-dust">{w.waiting}</p>
            )}
          </li>
        ))}
      </ul>
    </section>
  );
}
