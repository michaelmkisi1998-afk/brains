'use client';

import type { ReactNode } from 'react';
import { Titled } from '@/components/button';
import { Area, Field } from '@/components/form';
import type { Titles } from '@/lib/forms';
import { words } from '@/lib/words';

const w = words.forms;

/** The same words in each language of the form, one field for each. */
export function WordsFields({
  id,
  label,
  hint,
  languages,
  value,
  put,
  most,
  long = false,
  optional = false,
}: {
  id: string;
  label: string;
  hint?: string;
  languages: string[];
  value: Titles | null | undefined;
  put: (language: string, text: string) => void;
  most: number;
  long?: boolean;
  optional?: boolean;
}) {
  return languages.map((language) => {
    const name = w.languageNames[language] ?? language;
    const props = {
      id: `${id}-${language}`,
      label: [
        languages.length > 1 ? `${label} (${name})` : label,
        optional && `(${words.optional})`,
      ]
        .filter(Boolean)
        .join(' '),
      hint,
      lang: language,
      maxLength: most,
      autoComplete: 'off',
      value: value?.[language] ?? '',
    };
    return long ? (
      <Area key={language} {...props} rows={2} onChange={(e) => put(language, e.target.value)} />
    ) : (
      <Field key={language} {...props} onChange={(e) => put(language, e.target.value)} />
    );
  });
}

export function Tick({
  label,
  hint,
  id,
  ...input
}: {
  label: string;
  hint?: string;
  id: string;
  checked: boolean;
  onChange: (yes: boolean) => void;
}) {
  return (
    <div className="mb-3">
      <label className="flex min-h-12 cursor-pointer items-center gap-3">
        <input
          id={id}
          type="checkbox"
          checked={input.checked}
          aria-describedby={hint ? `${id}-hint` : undefined}
          onChange={(e) => input.onChange(e.target.checked)}
          className="size-5 shrink-0 accent-brass"
        />
        {label}
      </label>
      {hint && (
        <p id={`${id}-hint`} className="pl-8 text-small text-dust">
          {hint}
        </p>
      )}
    </div>
  );
}

/** One part of the editor under its own heading. */
export function Piece({
  of,
  id,
  children,
}: {
  of: readonly [string, string];
  id: string;
  children: ReactNode;
}) {
  return (
    <section aria-labelledby={id} className="mt-6 border-t border-line pt-4">
      <h4 id={id} className="mb-2 font-label text-label font-semibold uppercase">
        <Titled of={of} />
      </h4>
      {children}
    </section>
  );
}
