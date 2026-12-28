'use client';

import Link from 'next/link';
import { useState } from 'react';
import { Button } from '@/components/button';
import { type Errors, Field, isEmail, Problems, useSend } from '@/components/form';
import { Gate } from '@/components/gate';
import { api, ask } from '@/lib/api';
import { useNotices } from '@/lib/notices';
import { words } from '@/lib/words';

export function SignUp() {
  const [name, setName] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [sentTo, setSentTo] = useState('');
  const form = useSend(
    () => {
      const errors: Errors = {};
      if (!name.trim()) errors.name = words.missing.name;
      if (!isEmail(email)) errors.email = words.missing.email;
      if (password.length < 10) errors.password = words.missing.shortPassword;
      return errors;
    },
    async () => {
      const body = { full_name: name, email: email.trim(), password, locale: 'en' as const };
      await ask(api.POST('/api/v1/auth/sign-up', { body }));
      setSentTo(email.trim());
    },
  );
  const joining = useNotices().data?.new_accounts;
  if (sentTo) return <CheckEmail email={sentTo} change={() => setSentTo('')} />;
  return (
    <Gate
      title={words.signUp.title}
      line={words.signUp.line}
      below={
        <p>
          {words.signUp.have} <Link href="/sign-in">{words.signIn.button[1]}</Link>
        </p>
      }
    >
      <form noValidate onSubmit={form.submit}>
        {!form.refusal && (joining === 'closed' || joining === 'invitation') && (
          <p role="status" className="mb-6 border-l-[3px] border-brass bg-raised p-4">
            {joining === 'closed' ? words.notices.noNew : words.notices.invited}
          </p>
        )}
        <Problems form={form} />
        <Field
          id="name"
          {...words.fields.name}
          autoComplete="name"
          value={name}
          onChange={(e) => setName(e.target.value)}
          error={form.errors.name}
        />
        <Field
          id="email"
          {...words.fields.email}
          type="email"
          autoComplete="username"
          value={email}
          onChange={(e) => setEmail(e.target.value)}
          error={form.errors.email}
        />
        <Field
          id="password"
          {...words.fields.newPassword}
          type="password"
          autoComplete="new-password"
          hint={words.hints.password}
          value={password}
          onChange={(e) => setPassword(e.target.value)}
          error={form.errors.password}
        />
        <Button
          type="submit"
          data-sound="gate"
          label={words.signUp.button}
          busy={form.busy}
          className="mt-2 w-full"
        />
        <p className="mt-6 text-small text-dust">
          {words.footer.signUp} {/* In a new tab, so that nothing typed here is lost. */}
          <a href="/privacy" target="_blank" rel="noopener">
            {words.footer.privacy} ({words.footer.newTab})
          </a>
        </p>
      </form>
    </Gate>
  );
}

function CheckEmail({ email, change }: { email: string; change: () => void }) {
  const [sent, setSent] = useState(false);
  const form = useSend(
    () => ({}),
    async () => {
      await ask(api.POST('/api/v1/auth/confirm-email/resend', { body: { email } }));
      setSent(true);
    },
  );
  return (
    <Gate title={words.checkEmail.title} line={words.checkEmail.line}>
      <Problems form={form} />
      <p>{words.checkEmail.body(email)}</p>
      <p className="my-4 text-dust">{words.checkEmail.none}</p>
      <p role="status">{sent && words.checkEmail.sent}</p>
      <div className="mt-4 flex flex-wrap gap-2">
        <Button
          label={words.checkEmail.again}
          kind="quiet"
          busy={form.busy}
          onClick={form.submit}
        />
        <Button label={words.checkEmail.change} kind="quiet" onClick={change} />
      </div>
    </Gate>
  );
}
