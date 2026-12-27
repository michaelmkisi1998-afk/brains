'use client';

import { useQueryClient } from '@tanstack/react-query';
import Link from 'next/link';
import { useRouter } from 'next/navigation';
import { useState } from 'react';
import { Button } from '@/components/button';
import { type Errors, Field, isEmail, Problems, useSend } from '@/components/form';
import { Gate } from '@/components/gate';
import { api, ask } from '@/lib/api';
import { words } from '@/lib/words';

export function SignIn() {
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const router = useRouter();
  const store = useQueryClient();
  const form = useSend(
    () => {
      const errors: Errors = {};
      if (!isEmail(email)) errors.email = words.missing.email;
      if (!password) errors.password = words.missing.password;
      return errors;
    },
    async () => {
      const body = { email: email.trim(), password };
      const me = await ask(api.POST('/api/v1/auth/sign-in', { body }));
      store.clear();
      store.setQueryData(['me'], me);
      router.replace('/home');
    },
  );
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
