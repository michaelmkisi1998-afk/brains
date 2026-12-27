'use client';

import Link from 'next/link';
import { useRouter } from 'next/navigation';
import { useState } from 'react';
import { useEnter } from '@/app/sign-in/form';
import { Button } from '@/components/button';
import { type Errors, Field, Problems, useSend } from '@/components/form';
import { Gate } from '@/components/gate';
import { api, ask } from '@/lib/api';
import { useLinkToken } from '@/lib/link-token';
import { words } from '@/lib/words';

export function ConfirmEmail() {
  const token = useLinkToken();
  const [password, setPassword] = useState('');
  const router = useRouter();
  const enter = useEnter();
  const form = useSend(
    () => (password ? ({} as Errors) : { password: words.missing.password }),
    async () => {
      const body = { token: token ?? '', password };
      const { me } = await ask(api.POST('/api/v1/auth/confirm-email', { body }));
      if (me) enter(me);
      else router.replace('/sign-in');
    },
  );
  return (
    <Gate title={words.confirm.title} line={words.confirm.line}>
      {token === '' ? (
        <p>
          {words.confirm.noLink} <Link href="/sign-in">{words.reset.back}</Link>
        </p>
      ) : (
        <form noValidate onSubmit={form.submit}>
          <Problems form={form}>
            {form.refusal?.type === 'link_not_valid' && (
              <Link href="/sign-in">{words.reset.back}</Link>
            )}
          </Problems>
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
          <Button type="submit" label={words.confirm.button} busy={form.busy} className="w-full" />
          <p className="mt-6">
            {words.signIn.lost} <Link href="/reset-password">{words.signIn.reset}</Link>
          </p>
        </form>
      )}
    </Gate>
  );
}
