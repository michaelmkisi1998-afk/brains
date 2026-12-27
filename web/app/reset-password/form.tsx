'use client';

import Link from 'next/link';
import { useState } from 'react';
import { Button } from '@/components/button';
import { type Errors, Field, isEmail, Problems, useSend } from '@/components/form';
import { Gate } from '@/components/gate';
import { api, ask } from '@/lib/api';
import { useLinkToken } from '@/lib/link-token';
import { words } from '@/lib/words';

export function ResetPassword() {
  const token = useLinkToken();
  const [stale, setStale] = useState(false);
  const back = <Link href="/sign-in">{words.reset.back}</Link>;
  return (
    <Gate title={words.reset.title} line={words.reset.line} below={back}>
      {token && !stale ? (
        <NewPassword token={token} askAgain={() => setStale(true)} />
      ) : (
        <AskForLink />
      )}
    </Gate>
  );
}

function AskForLink() {
  const [email, setEmail] = useState('');
  const [sentTo, setSentTo] = useState('');
  const form = useSend(
    () => (isEmail(email) ? ({} as Errors) : { email: words.missing.email }),
    async () => {
      await ask(api.POST('/api/v1/auth/password-reset', { body: { email: email.trim() } }));
      setSentTo(email.trim());
    },
  );
  if (sentTo) return <p role="status">{words.reset.sent(sentTo)}</p>;
  return (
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
      <Button type="submit" label={words.reset.ask} busy={form.busy} className="w-full" />
    </form>
  );
}

function NewPassword({ token, askAgain }: { token: string; askAgain: () => void }) {
  const [password, setPassword] = useState('');
  const [done, setDone] = useState(false);
  const form = useSend(
    () => (password.length >= 10 ? ({} as Errors) : { password: words.missing.shortPassword }),
    async () => {
      await ask(api.POST('/api/v1/auth/password-reset/finish', { body: { token, password } }));
      setDone(true);
    },
  );
  if (done) return <p role="status">{words.signIn.saved}</p>;
  return (
    <form noValidate onSubmit={form.submit}>
      <Problems form={form}>
        {form.refusal?.type === 'link_not_valid' && (
          <Button label={words.reset.ask} kind="quiet" onClick={askAgain} className="mt-3" />
        )}
      </Problems>
      <Field
        id="password"
        {...words.fields.newPassword}
        type="password"
        autoComplete="new-password"
        hint={words.hints.password}
        value={password}
        onChange={(e) => setPassword(e.target.value)}
        onBlur={form.recheck}
        error={form.errors.password}
      />
      <Button type="submit" label={words.reset.save} busy={form.busy} className="w-full" />
    </form>
  );
}
