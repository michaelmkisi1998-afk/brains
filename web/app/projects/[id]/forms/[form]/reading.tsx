import { Fragment } from 'react';
import { finder, inWords, limitsInWords, ruleInWords, sumInWords } from '@/lib/form-words';
import type { Definition, QuestionText } from '@/lib/forms';
import { inOrder, namesOf, type Part } from '@/lib/research';
import { words } from '@/lib/words';

const w = words.forms;
const r = w.reading;

/** A whole form to read. Nothing here can change. */
export function Reading({
  definition,
  serves,
  parts,
}: {
  definition: Definition;
  serves: Record<string, string[]>;
  parts: Part[];
}) {
  const { languages, sections, requires_consent, consent_text, gps_enabled } = definition;
  const first = languages[0] ?? 'en';
  const find = finder(definition);
  const names = namesOf(inOrder(parts));
  const one = (question: QuestionText, number: string) => {
    const { key, type, label, hint, constraints, options, relevance, calculation } = question;
    const facts: [string, string][] = [
      [r.choices, (options ?? []).map((o) => inWords(o.label, first) || o.value).join(', ')],
      [r.limits, limitsInWords(type, constraints)],
      [r.rule, relevance ? ruleInWords(relevance, find, first) : ''],
      [r.sum, calculation ? sumInWords(calculation, find, first) : ''],
      [r.serves, (serves[key] ?? []).flatMap((id) => names.get(id) ?? []).join(', ')],
      [r.key, key],
    ];
    const marks = [
      w.types[type],
      question.required && r.required,
      question.identifier && r.identifying,
    ];
    return (
      <li key={key} className="border-b border-raised py-3">
        <p className="font-semibold">
          {number}. {inWords(label, first) || w.noWords}
        </p>
        {languages.slice(1).map((language) => (
          <p key={language} lang={language}>
            {label[language]}
          </p>
        ))}
        {hint?.[first] && <p className="text-dust">{hint[first]}</p>}
        <p className="text-small text-dust">{marks.filter(Boolean).join(' · ')}</p>
        <dl className="text-small">
          {facts
            .filter(([, value]) => value)
            .map(([name, value]) => (
              <div key={name}>
                <dt className="inline text-dust">{name}: </dt>
                <dd className="inline">{value}</dd>
              </div>
            ))}
        </dl>
        {question.questions && (
          <ol className="mt-2 border-l-2 border-line pl-4">
            {question.questions.map((child, n) => one(child, `${number}.${n + 1}`))}
          </ol>
        )}
      </li>
    );
  };
  let number = 0;
  return (
    <div className="max-w-prose">
      <p className="text-dust">
        {[
          languages.map((l) => w.languageNames[l] ?? l).join(', '),
          !requires_consent && r.noConsent,
          gps_enabled && r.gps,
        ]
          .filter(Boolean)
          .join('. ')}
      </p>
      {requires_consent &&
        languages.map((language) => (
          <Fragment key={language}>
            <h3 className="mt-4 font-semibold">
              {w.consentText}
              {languages.length > 1 && ` (${w.languageNames[language] ?? language})`}
            </h3>
            <p lang={language} className="whitespace-pre-line">
              {consent_text?.[language]}
            </p>
          </Fragment>
        ))}
      {sections.map((section, n) => (
        // biome-ignore lint/suspicious/noArrayIndexKey: a section has no other name.
        <section key={n} aria-labelledby={`section-${n}`} className="mt-6">
          <h3 id={`section-${n}`} className="font-label text-label font-semibold">
            {w.section(n + 1)}: {inWords(section.title, first) || w.noSectionTitle}
          </h3>
          {section.relevance && (
            <p className="text-small">
              <span className="text-dust">{r.rule}: </span>
              {ruleInWords(section.relevance, find, first)}
            </p>
          )}
          <ol>
            {section.questions.map((question) => {
              number += 1;
              return one(question, String(number));
            })}
          </ol>
        </section>
      ))}
    </div>
  );
}
