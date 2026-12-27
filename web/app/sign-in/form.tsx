'use client';

import { useQueryClient } from '@tanstack/react-query';
import Link from 'next/link';
import { useRouter } from 'next/navigation';
import { useEffect, useRef, useState } from 'react';
import { CodeField } from '@/app/account/account';
import { Button } from '@/components/button';
import { type Errors, Field, isEmail, Problems, useSend } from '@/components/form';
import { Gate } from '@/components/gate';
import { api, ask, type Me } from '@/lib/api';
import { words } from '@/lib/words';

export function SignIn() {
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [codeNeeded, setCodeNeeded] = useState(false);
  const enter = useEnter();
  const form = useSend(
    () => {
      const errors: Errors = {};
      if (!isEmail(email)) errors.email = words.missing.email;
      if (!password) errors.password = words.missing.password;
      return errors;
    },
    async () => {
      const body = { email: email.trim(), password };
      const { me } = await ask(api.POST('/api/v1/auth/sign-in', { body }));
      setPassword('');
      if (me) enter(me);
      else setCodeNeeded(true);
    },
  );
  if (codeNeeded) return <SecurityCheck enter={enter} back={() => setCodeNeeded(false)} />;
  return (
    <Gate
      title={words.signIn.title}
      line={words.signIn.line}
      below={
        <p>
          {words.signIn.newHere} <Link href="/sign-up">{words.signUp.link[1]}</Link>
        </p>
      }
    >
      <form noValidate onSubmit={form.submit}>
        <Problems form={form} />
        <Field
          id="email"
          {...words.fields.email}
          type="email"
          autoComplete="username"
          value={email}
          onChange={(e) => setEmail(e.target.value)}
          onBlur={form.recheck}
          error={form.errors.email}
        />
        <Field
          id="password"
          {...words.fields.password}
          type="password"
          autoComplete="current-password"
          value={password}
          onChange={(e) => setPassword(e.target.value)}
          onBlur={form.recheck}
          error={form.errors.password}
        />
        <Button
          type="submit"
          label={words.signIn.button}
          busy={form.busy}
          className="mt-2 w-full"
        />
      </form>
      <p className="mt-6">
        {words.signIn.lost} <Link href="/reset-password">{words.signIn.reset}</Link>
      </p>
    </Gate>
  );
}

/** Opens the app for this person, with nothing left from anyone before them. */
export function useEnter() {
  const router = useRouter();
  const store = useQueryClient();
  return (me: Me) => {
    store.clear();
    store.setQueryData(['me'], me);
    router.replace('/home');
  };
}

function SecurityCheck({ enter, back }: { enter: (me: Me) => void; back: () => void }) {
  const [code, setCode] = useState('');
  const title = useRef<HTMLHeadingElement>(null);
  useEffect(() => title.current?.focus(), []);
  const form = useSend(
    () => (code.trim().length >= 6 ? ({} as Errors) : { code: words.missing.code }),
    async () => enter(await ask(api.POST('/api/v1/auth/two-step/enter', { body: { code } }))),
  );
  return (
    <Gate title={words.signIn.code[0]} line={words.signIn.code[1]} heading={title}>
      <form noValidate onSubmit={form.submit}>
        <Problems form={form} />
        <CodeField
          value={code}
          change={setCode}
          recheck={form.recheck}
          error={form.errors.code}
          hint={words.hints.recovery}
        />
        <Button type="submit" label={words.signIn.enter} busy={form.busy} className="w-full" />
      </form>
      <button
        type="button"
        onClick={back}
        className="mt-6 min-h-12 cursor-pointer text-intel underline"
      >
        {words.signIn.startAgain}
      </button>
    </Gate>
  );
}
