'use client';

import { useState } from 'react';
import { Field } from '@/components/form';
import { putWords } from '@/lib/form-model';
import { words } from '@/lib/words';
import type { Bench } from './bench';
import { Tick, WordsFields } from './words-fields';

const w = words.forms;

/** The name, the languages, consent and places: what holds for every question. */
export function FormSettings({ model, change, tools }: Bench) {
  const [title, setTitle] = useState(model.title);
  // Undo, or another text from the server, changes the name under this field.
  const [seen, setSeen] = useState(model.title);
  if (seen !== model.title) {
    setSeen(model.title);
    if (title.trim() !== model.title.trim()) setTitle(model.title);
  }
  const { languages } = model;
  const known = [...new Set([...Object.keys(w.languageNames), ...languages])];
  return (
    <>
      <Field
        id="form-title"
        label={w.title}
        hint={w.titleHint}
        maxLength={500}
        autoComplete="off"
        value={title}
        onChange={(e) => {
          const text = e.target.value;
          setTitle(text);
          // A form without a name cannot be saved, so the last name stays until there is a new one.
          if (text.trim()) change((now) => ({ ...now, title: text }), 'title');
        }}
        error={title.trim() ? undefined : w.noTitle}
      />
      {tools && (
        <fieldset className="mb-4 min-w-0">
          <legend className="font-semibold">{w.languages}</legend>
          <p className="text-small text-dust">{w.languagesHint}</p>
          {known.map((language) => (
            <Tick
              key={language}
              id={`language-${language}`}
              label={w.languageNames[language] ?? language}
              checked={languages.includes(language)}
              hint={languages.length === 1 && languages[0] === language ? w.oneLanguage : undefined}
              onChange={(yes) =>
                change((now) => {
                  const next = yes
                    ? [...now.languages, language]
                    : now.languages.filter((one) => one !== language);
                  return next.length ? { ...now, languages: next } : now;
                })
              }
            />
          ))}
        </fieldset>
      )}
      {tools && (
        <Tick
          id="consent"
          label={w.consent}
          hint={w.consentHint}
          checked={!!model.requires_consent}
          onChange={(yes) => change((now) => ({ ...now, requires_consent: yes }))}
        />
      )}
      {model.requires_consent && (
        <WordsFields
          id="consent-text"
          label={w.consentText}
          hint={w.consentTextHint}
          languages={languages}
          most={20_000}
          long
          value={model.consent_text}
          put={(language, text) =>
            change(
              (now) => ({ ...now, consent_text: putWords(now.consent_text, language, text) }),
              `consent-${language}`,
            )
          }
        />
      )}
      {tools && (
        <Tick
          id="gps"
          label={w.gps}
          hint={w.gpsHint}
          checked={!!model.gps_enabled}
          onChange={(yes) => change((now) => ({ ...now, gps_enabled: yes }))}
        />
      )}
    </>
  );
}
