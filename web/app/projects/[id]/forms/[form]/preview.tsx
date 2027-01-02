'use client';

import { useEffect, useRef, useState } from 'react';
import { Button } from '@/components/button';
import { Respondent } from '@/components/respondent';
import type { Capture } from '@/components/respondent-question';
import type { Json } from '@/lib/form-rules';
import { inWords } from '@/lib/form-words';
import type { FormText } from '@/lib/forms';
import { dateHere, type Filled, lookAtForm, NOTHING, stepsOf } from '@/lib/respond';
import { words } from '@/lib/words';

const w = words.forms.preview;

/** Made up, so that a required photo or place does not stop somebody who only tries the form. */
const PRETEND: Record<Parameters<Capture>[0], Json> = {
  location: { lat: -6.17, lon: 35.74, within: 10 },
  image: '0'.repeat(64),
  audio: '0'.repeat(64),
  file: '0'.repeat(64),
};
const pretend: Capture = async (kind) => PRETEND[kind];

/** The form as a respondent sees it, with answers that stay in this page and go nowhere. */
export function Preview({
  form: { title, definition },
  chosen,
}: {
  form: Pick<FormText, 'title' | 'definition'>;
  /** The short name of the question that is being changed, to show that one. */
  chosen?: string;
}) {
  const [filled, fill] = useState<Filled>(NOTHING);
  const [language, setLanguage] = useState('');
  const [tries, setTries] = useState(0);
  const { languages } = definition;
  const spoken = languages.includes(language) ? language : (languages[0] ?? 'en');
  const seen = lookAtForm(definition, { ...filled, consent: true }, dateHere());
  const steps = stepsOf(definition, seen);
  const path = steps.find((one) => one.question.key === chosen)?.path;

  // Choosing a question shows it, past the consent text. Typing in it does not lead back to it.
  const shown = useRef(chosen);
  useEffect(() => {
    if (shown.current === chosen) return;
    shown.current = chosen;
    if (path) fill((now) => ({ ...now, consent: true, at: path }));
  }, [chosen, path]);

  const questions = definition.sections.flatMap((one) =>
    one.questions.flatMap((q) => [q, ...(q.questions ?? [])]),
  );
  const asked = questions.find((one) => one.key === chosen);
  const worked = definition.sections
    .flatMap((one) => one.questions)
    .filter((one) => one.type === 'calculated' && seen.visible.includes(one.key));
  return (
    <>
      {languages.length > 1 && (
        <fieldset className="mb-3 flex flex-wrap gap-x-5">
          <legend className="sr-only">{w.language}</legend>
          {languages.map((one) => (
            <label key={one} className="flex min-h-11 cursor-pointer items-center gap-2">
              <input
                type="radio"
                name="preview-language"
                checked={spoken === one}
                onChange={() => setLanguage(one)}
                className="size-5 accent-brass"
              />
              {words.forms.languageNames[one] ?? one}
            </label>
          ))}
        </fieldset>
      )}
      <div className="overflow-hidden rounded-2xl border-[6px] border-raised">
        <div className="max-h-[34rem] min-h-96 overflow-y-auto bg-paper">
          <Respondent
            key={`${spoken}${tries}`}
            form={definition}
            title={title}
            language={spoken}
            filled={filled}
            fill={fill}
            capture={pretend}
          />
        </div>
      </div>
      <div className="mt-3">
        <Button
          kind="quiet"
          label={w.again}
          onClick={() => {
            fill(NOTHING);
            setTries((n) => n + 1);
          }}
        />
        <p className="mt-2 text-small text-dust">{w.safe}</p>
        {questions.some((one) => one.type in PRETEND) && (
          <p className="mt-2 text-small text-dust">{w.pretend}</p>
        )}
        {asked && asked.type !== 'calculated' && !path && (
          <p role="status" className="mt-2 text-small">
            <span aria-hidden="true" className="text-brass">
              ■{' '}
            </span>
            {w.skipped}
          </p>
        )}
        {worked.length > 0 && (
          <dl className="mt-3 border-l-[3px] border-line pl-3">
            <dt className="text-small text-dust">{w.workedOut}</dt>
            {worked.map((one) => (
              <dd key={one.key}>
                {inWords(one.label, spoken) || one.key}:{' '}
                <strong>{String(seen.values[one.key] ?? w.noResult)}</strong>
              </dd>
            ))}
          </dl>
        )}
      </div>
    </>
  );
}
