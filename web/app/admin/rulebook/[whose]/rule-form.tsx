'use client';

import { useEffect, useRef, useState } from 'react';
import { Marks } from '@/app/projects/[id]/rules/own-rule';
import { Button } from '@/components/button';
import { Area, Choice, type Errors, Field, Problems, useSend } from '@/components/form';
import { placeOf, RULES, titleOf, type Written } from '@/lib/rulebook';
import { type Mark, readValue, unitOf } from '@/lib/rules';
import { words } from '@/lib/words';

const w = words.rulebook;
/** The day here, and not in London: "2026-12-30". */
const today = () => new Date().toLocaleDateString('en-CA');

/** One rule with its proof. It goes into the draft, and into force only when that is published. */
export function RuleForm({
  old,
  taken,
  proof,
  save,
  close,
}: {
  old?: Written;
  /** Where the draft has a rule already. */
  taken: string[];
  /** A rule of a school needs all of its proof before it can be published. */
  proof: boolean;
  save: (rule: Written) => Promise<void>;
  close: () => void;
}) {
  const [key, setKey] = useState(old?.key ?? '');
  const [holds, setHolds] = useState<Written['applies_to']>(old?.applies_to ?? 'all');
  const sheet = key === 'mark_sheet';
  const [text, setText] = useState(old && !sheet ? String(old.value) : '');
  const [marks, setMarks] = useState<Mark[]>(
    sheet && Array.isArray(old?.value) ? old.value : [{ part: '', marks: 0 }],
  );
  const [url, setUrl] = useState(old?.source_url ?? '');
  const [page, setPage] = useState(old?.source_page ?? '');
  const [exact, setExact] = useState(old?.source_words ?? '');
  const [year, setYear] = useState(old?.document_year ? String(old.document_year) : '');
  const [checked, setChecked] = useState(old?.checked_on ?? today());
  const box = useRef<HTMLFormElement>(null);
  useEffect(() => box.current?.querySelector<HTMLElement>('select')?.focus(), []);
  const value = key ? readValue(key, text, marks) : undefined;
  const choices = words.rules.choices[key];
  const valueWrong = sheet
    ? words.rules.own.marks
    : choices
      ? words.rules.own.missing
      : words.rules.own.number;
  const form = useSend(
    (): Errors => ({
      ...(!key
        ? { 'rule-key': w.chooseRule }
        : taken.includes(placeOf({ key, applies_to: holds }))
          ? { 'rule-key': w.twice }
          : {}),
      ...(key && value === undefined ? { 'rule-value': valueWrong } : {}),
      ...(!url.trim() || /^https?:\/\/\S+$/.test(url.trim()) ? {} : { 'rule-url': w.linkWrong }),
      ...(!year.trim() || /^(19[5-9]\d|20\d\d|2100)$/.test(year.trim())
        ? {}
        : { 'rule-year': w.yearWrong }),
      ...(checked ? {} : { 'rule-checked': w.noChecked }),
    }),
    () =>
      save({
        key,
        applies_to: holds,
        value,
        source_url: url.trim() || null,
        source_page: page.trim() || null,
        source_words: exact.trim() || null,
        document_year: year.trim() ? Number(year) : null,
        checked_on: checked,
      }),
  );
  const extra = proof ? '' : ` (${words.optional})`;
  return (
    <form
      ref={box}
      noValidate
      onSubmit={form.submit}
      aria-label={old ? `${w.edit}: ${titleOf(old)}` : w.addRule}
      className="my-4 max-w-2xl border-t-[3px] border-brass bg-panel p-4 sm:p-6"
    >
      <Problems form={form} />
      <Choice
        id="rule-key"
        label={<span className="font-semibold">{w.rule}</span>}
        empty={w.choose}
        options={RULES}
        value={key}
        onChange={(e) => {
          setKey(e.target.value);
          setText('');
        }}
      />
      <Choice
        id="rule-holds"
        label={<span className="font-semibold">{w.for}</span>}
        options={w.applies}
        value={holds}
        onChange={(e) => setHolds(e.target.value as Written['applies_to'])}
      />
      {sheet ? (
        <div id="rule-value" tabIndex={-1}>
          <Marks marks={marks} change={setMarks} error={form.errors['rule-value'] ?? ''} />
        </div>
      ) : choices ? (
        <Choice
          id="rule-value"
          label={<span className="font-semibold">{w.value}</span>}
          empty={w.choose}
          options={choices}
          value={text}
          onChange={(e) => setText(e.target.value)}
        />
      ) : (
        key && (
          <Field
            id="rule-value"
            label={w.value}
            plain={unitOf(key)}
            inputMode="decimal"
            autoComplete="off"
            value={text}
            onChange={(e) => setText(e.target.value)}
            error={form.errors['rule-value']}
          />
        )
      )}
      <Field
        id="rule-url"
        label={w.link + extra}
        hint={w.linkHint}
        type="url"
        maxLength={1000}
        autoComplete="off"
        value={url}
        onChange={(e) => setUrl(e.target.value)}
        error={form.errors['rule-url']}
      />
      <Field
        id="rule-page"
        label={w.page + extra}
        maxLength={3000}
        autoComplete="off"
        value={page}
        onChange={(e) => setPage(e.target.value)}
      />
      <Area
        id="rule-words"
        label={w.words + extra}
        hint={w.wordsHint}
        maxLength={3000}
        value={exact}
        onChange={(e) => setExact(e.target.value)}
      />
      <Field
        id="rule-year"
        label={`${w.year} (${words.optional})`}
        inputMode="numeric"
        maxLength={4}
        autoComplete="off"
        value={year}
        onChange={(e) => setYear(e.target.value)}
        error={form.errors['rule-year']}
      />
      <Field
        id="rule-checked"
        label={w.checked}
        type="date"
        max={today()}
        value={checked}
        onChange={(e) => setChecked(e.target.value)}
        error={form.errors['rule-checked']}
      />
      <div className="flex flex-wrap gap-2">
        <Button type="submit" label={w.put} busy={form.busy} />
        <Button kind="quiet" label={w.cancel} onClick={close} />
      </div>
    </form>
  );
}
