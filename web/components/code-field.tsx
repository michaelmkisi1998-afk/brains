import { words } from '@/lib/words';
import { Field } from './form';

export function CodeField(p: {
  value: string;
  change: (text: string) => void;
  error?: string;
  hint?: string;
}) {
  return (
    <Field
      id="code"
      {...words.fields.code}
      hint={p.hint}
      autoComplete="one-time-code"
      autoCapitalize="none"
      spellCheck={false}
      value={p.value}
      onChange={(e) => p.change(e.target.value)}
      error={p.error}
    />
  );
}
