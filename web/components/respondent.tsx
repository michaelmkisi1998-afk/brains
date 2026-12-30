'use client';

import { type ReactNode, useEffect, useRef, useState } from 'react';
import type { Json } from '@/lib/form-rules';
import type { Definition } from '@/lib/forms';
import {
  answer,
  answerTo,
  dateHere,
  END,
  type Filled,
  faultsOf,
  lookAtForm,
  type Step,
  stepsOf,
} from '@/lib/respond';
import { type RespondentWords, respondentWords } from '@/words/respondent';
import { type Capture, Question } from './respondent-question';

/**
 * A form as the person who answers sees it: plain, light and silent, one question at a time. It
 * keeps nothing itself. Whoever shows it holds the answers.
 */
export function Respondent({
  form,
  title,
  language,
  filled,
  fill,
  capture,
}: {
  form: Definition;
  title: string;
  language: string;
  filled: Filled;
  fill: (next: Filled) => void;
  capture: Capture;
}) {
  const w = respondentWords(language);
  const box = useRef<HTMLDivElement>(null);
  // Only after Back, Next or a choice about consent. A page that shows this must keep its focus.
  const [turns, setTurns] = useState(0);
  const [tried, setTried] = useState('');
  useEffect(() => {
    if (turns) box.current?.focus();
  }, [turns]);
  const seen = lookAtForm(form, filled, dateHere());
  const steps = stepsOf(form, seen);
  const ended = filled.at === END;
  const at = ended ? steps.length : Math.max(0, placeIn(steps, filled.at));
  const step = steps[at];
  const wrong = step ? faultsOf(seen, step) : [];
  const go = (next: Filled) => {
    setTried('');
    setTurns((n) => n + 1);
    fill(next);
  };
  const onward = () => {
    if (!step) return;
    if (wrong.length) {
      setTried(step.path);
      return setTurns((n) => n + 1);
    }
    go({ ...filled, at: steps[at + 1]?.path ?? END });
  };
  const asks = form.requires_consent && filled.consent !== true;

  return (
    <div className="respondent" lang={language} data-sound="none">
      <p className="border-b border-ink-soft/40 px-4 py-2 text-[0.9375rem] font-semibold">
        {title}
      </p>
      <div ref={box} tabIndex={-1} className="p-4 outline-none">
        {asks && filled.consent === false ? (
          <Says title={w.refused} body={w.refusedBody} />
        ) : asks ? (
          <Consent
            w={w}
            text={form.consent_text?.[language] ?? ''}
            choose={(consent) => go({ ...filled, consent, answers: {}, at: undefined })}
          />
        ) : !steps.length ? (
          <p>{w.empty}</p>
        ) : step ? (
          <form
            noValidate
            onSubmit={(event) => {
              event.preventDefault();
              onward();
            }}
          >
            <Progress w={w} n={at + 1} all={steps.length} />
            <Question
              key={step.path}
              step={step}
              w={w}
              language={language}
              value={answerTo(filled, step)}
              put={(value: Json | undefined) =>
                fill({ ...answer(filled, step, value), at: step.path })
              }
              faults={tried === step.path ? wrong : []}
              capture={capture}
            />
            <Turn>
              <button
                type="button"
                disabled={!at}
                className="disabled:invisible"
                onClick={() => go({ ...filled, at: steps[at - 1]?.path })}
              >
                {w.back}
              </button>
              <button type="submit" data-next>
                {w.next}
              </button>
            </Turn>
          </form>
        ) : (
          <>
            <Says title={w.end} body={w.endBody} />
            <Turn>
              <button
                type="button"
                onClick={() => go({ ...filled, at: steps[steps.length - 1]?.path })}
              >
                {w.back}
              </button>
              <span />
            </Turn>
          </>
        )}
      </div>
    </div>
  );
}

/** Where a question stands now. One that is no longer asked leads back to the first. */
const placeIn = (steps: Step[], path?: string) => steps.findIndex((one) => one.path === path);

function Consent({
  w,
  text,
  choose,
}: {
  w: RespondentWords;
  text: string;
  choose: (yes: boolean) => void;
}) {
  return (
    <>
      <p className="font-semibold">{w.consent}</p>
      <p className="my-3 whitespace-pre-line">{text}</p>
      {/* The same size, colour and order of weight: neither answer is the better one. */}
      <div className="mt-6 grid gap-3">
        <button type="button" onClick={() => choose(true)}>
          {w.agree}
        </button>
        <button type="button" onClick={() => choose(false)}>
          {w.disagree}
        </button>
      </div>
    </>
  );
}

const Says = ({ title, body }: { title: string; body: string }) => (
  <>
    <p className="font-semibold">{title}</p>
    <p className="my-3">{body}</p>
  </>
);

const Turn = ({ children }: { children: ReactNode }) => (
  <div className="mt-8 grid grid-cols-2 gap-3">{children}</div>
);

function Progress({ w, n, all }: { w: RespondentWords; n: number; all: number }) {
  const text = w.progress(n, all);
  return (
    <div className="mb-5">
      <p className="text-[0.9375rem] text-ink-soft">{text}</p>
      <progress value={n} max={all} aria-label={text} />
    </div>
  );
}
