'use client';

import { useQueryClient } from '@tanstack/react-query';
import { useRouter } from 'next/navigation';
import { toDataURL } from 'qrcode';
import { type ReactNode, useState } from 'react';
import { Button } from '@/components/button';
import { CodeField } from '@/components/code-field';
import { type Errors, Field, Problems, useSend } from '@/components/form';
import { Frame } from '@/components/frame';
import { useLeaving } from '@/components/leaving';
import { Volume } from '@/components/sounds';
import { api, ask, type Me } from '@/lib/api';
import { belongsTo } from '@/lib/device-store';
import { words } from '@/lib/words';
import { Rank } from './rank';

const w = words.account;

export function Account() {
  return (
    <Frame>
      {(me) => (
        <div className="max-w-2xl">
          <h1>{w.title}</h1>
          <p className="text-dust">{w.line}</p>
          <p className="mt-6">
            <span className="font-semibold">{me.full_name}</span>
            <br />
            {me.email}
          </p>
          <Part of={words.missions.rank}>
            <Rank />
          </Part>
          <Part of={w.sound}>
            <Volume />
          </Part>
          <Part of={w.twoStep}>
            <TwoStep me={me} />
          </Part>
          <Part of={w.everywhere}>
            <Everywhere />
          </Part>
        </div>
      )}
    </Frame>
  );
}

function Part({
  of: [title, line],
  children,
}: {
  of: readonly [string, string];
  children: ReactNode;
}) {
  return (
    <section className="mt-10 border-t border-raised pt-6">
      <h2>{title}</h2>
      <p className="mb-4 text-dust">{line}</p>
      {children}
    </section>
  );
}

function TwoStep({ me }: { me: Me }) {
  const [password, setPassword] = useState('');
  const [secret, setSecret] = useState<{ key: string; picture: string }>();
  const [codes, setCodes] = useState<string[]>();
  const store = useQueryClient();
  const form = useSend(
    () => (password ? ({} as Errors) : { password: words.missing.password }),
    async () => {
      const got = await ask(api.POST('/api/v1/auth/two-step/start', { body: { password } }));
      setSecret({
        key: got.secret,
        picture: await toDataURL(got.address, { margin: 2, width: 220 }),
      });
      setPassword('');
    },
  );
  if (codes) {
    return (
      <div role="status">
        <h3 className="font-semibold">{w.codes}</h3>
        <p>{w.codesBody}</p>
        <ul className="my-4 grid max-w-sm grid-cols-2 gap-2 bg-paper p-4 font-mono text-ink">
          {codes.map((code) => (
            <li key={code}>{code}</li>
          ))}
        </ul>
        <div className="flex flex-wrap gap-2 print:hidden">
          <Button label={w.print} kind="quiet" onClick={() => window.print()} />
          <Button
            label={w.saved}
            onClick={() => {
              setCodes(undefined);
              store.invalidateQueries({ queryKey: ['me'] });
            }}
          />
        </div>
      </div>
    );
  }
  if (me.two_step_on) {
    return (
      <>
        <p className="mb-4">
          <span aria-hidden="true" className="text-clear">
            ✓{' '}
          </span>
          {w.on}
        </p>
        <NewCodes done={setCodes} />
      </>
    );
  }
  if (secret) return <Scan secret={secret} done={setCodes} />;
  return (
    <form noValidate onSubmit={form.submit} className="max-w-sm">
      <p className="mb-4">{w.off}</p>
      <Problems form={form} />
      <Field
        id="password"
        {...words.fields.password}
        type="password"
        autoComplete="current-password"
        value={password}
        onChange={(e) => setPassword(e.target.value)}
        error={form.errors.password}
      />
      <Button type="submit" label={w.turnOn} busy={form.busy} />
    </form>
  );
}

/** For codes that were used up, seen by somebody else or lost. */
function NewCodes({ done }: { done: (codes: string[]) => void }) {
  const [open, setOpen] = useState(false);
  const [code, setCode] = useState('');
  const form = useSend(
    () => (code.trim().length >= 6 ? ({} as Errors) : { code: words.missing.code }),
    async () => {
      done((await ask(api.POST('/api/v1/auth/two-step/new-codes', { body: { code } }))).codes);
    },
  );
  if (!open) return <Button label={w.newCodes} kind="quiet" onClick={() => setOpen(true)} />;
  return (
    <form noValidate onSubmit={form.submit} aria-label={w.newCodes} className="max-w-sm">
      <p className="mb-4">{w.newCodesBody}</p>
      <Problems form={form} />
      <CodeField value={code} change={setCode} error={form.errors.code} />
      <div className="flex flex-wrap gap-2">
        <Button type="submit" label={w.newCodesGo} busy={form.busy} />
        <Button label={w.newCodesNo} kind="quiet" onClick={() => setOpen(false)} />
      </div>
    </form>
  );
}

function Scan({
  secret,
  done,
}: {
  secret: { key: string; picture: string };
  done: (codes: string[]) => void;
}) {
  const [code, setCode] = useState('');
  const form = useSend(
    () => (code.trim().length >= 6 ? ({} as Errors) : { code: words.missing.code }),
    async () => {
      done((await ask(api.POST('/api/v1/auth/two-step/turn-on', { body: { code } }))).codes);
    },
  );
  return (
    <form noValidate onSubmit={form.submit} className="max-w-sm">
      <p>{w.scan}</p>
      {/* biome-ignore lint/performance/noImgElement: made in the browser, so there is nothing to optimise. */}
      <img src={secret.picture} alt="" width={220} height={220} className="my-4" />
      <p className="text-small text-dust">{w.type}</p>
      <p className="mb-4 font-mono break-all">{secret.key}</p>
      <Problems form={form} />
      <CodeField value={code} change={setCode} error={form.errors.code} />
      <Button type="submit" label={w.confirm} busy={form.busy} />
    </form>
  );
}

function Everywhere() {
  const leaving = useLeaving();
  const router = useRouter();
  const store = useQueryClient();
  const form = useSend(
    () => ({}),
    async () => {
      if (!(await leaving.mayGo())) return;
      await ask(api.POST('/api/v1/auth/sign-out-everywhere'));
      await belongsTo(undefined).catch(() => {});
      store.clear();
      router.replace('/sign-in');
    },
  );
  return (
    <>
      <Problems form={form} />
      <Button label={w.everywhereButton} kind="quiet" busy={form.busy} onClick={form.submit} />
      {leaving.dialog}
    </>
  );
}
