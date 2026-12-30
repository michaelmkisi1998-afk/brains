'use client';

import { useQueryClient } from '@tanstack/react-query';
import { useEffect, useRef, useState } from 'react';
import { Button } from '@/components/button';
import { Area, type Errors, Problems, useSend } from '@/components/form';
import { plansApi, plansKey } from '@/lib/plans';
import { words } from '@/lib/words';
import type { Shared } from './plan';

const w = words.plan;
type Fact = keyof typeof w.facts;
const FACTS = Object.keys(w.facts) as Fact[];
const BOX = 'mb-3 flex min-h-12 cursor-pointer items-center gap-3';

/** Asks for three facts before the plan is closed for good. */
export function Lock({
  project,
  plan,
  replaces,
  seen: already,
  say,
  put,
  close,
}: Shared & { replaces: boolean; seen: boolean; close: () => void }) {
  const [ticked, setTicked] = useState<Partial<Record<Fact, boolean>>>({});
  const [seen, setSeen] = useState<boolean | undefined>(already || undefined);
  const [reason, setReason] = useState('');
  const store = useQueryClient();
  const box = useRef<HTMLHeadingElement>(null);
  useEffect(() => box.current?.focus(), []);
  const form = useSend(
    (): Errors => ({
      ...Object.fromEntries(
        FACTS.filter((one) => !ticked[one]).map((one) => [`lock-${one}`, w.tick]),
      ),
      ...(seen === undefined ? { 'lock-seen': w.chooseSeen } : {}),
      ...(replaces && reason.trim().length < 10 ? { 'lock-reason': w.noReason } : {}),
    }),
    async () => {
      const body = { data_already_seen: !!seen, reason: replaces ? reason.trim() : null };
      put(await plansApi(project).lock(plan.id, body, plan.row_version));
      await store.invalidateQueries({ queryKey: plansKey(project) });
      close();
      say(w.locked);
    },
  );
  return (
    <form
      noValidate
      onSubmit={form.submit}
      aria-labelledby="lock-title"
      className="max-w-2xl border-t-[3px] border-brass bg-panel p-4 sm:p-6"
    >
      <h3 id="lock-title" ref={box} tabIndex={-1} className="outline-none">
        {w.lockTitle}
      </h3>
      <p className="my-3">{w.lockBody}</p>
      <Problems form={form} />
      {FACTS.map((one) => (
        <label key={one} className={BOX}>
          <input
            id={`lock-${one}`}
            type="checkbox"
            checked={!!ticked[one]}
            aria-invalid={form.errors[`lock-${one}`] ? true : undefined}
            onChange={(e) => setTicked({ ...ticked, [one]: e.target.checked })}
            className="size-5 shrink-0 accent-brass"
          />
          {w.facts[one]}
        </label>
      ))}
      {already ? (
        <p className="mb-4">{w.seenAlready}</p>
      ) : (
        <fieldset id="lock-seen" tabIndex={-1} className="mb-4 min-w-0">
          <legend className="font-semibold">{w.seen}</legend>
          <p className="text-small text-dust">{w.seenHint}</p>
          {(['no', 'yes'] as const).map((one) => (
            <label key={one} className={BOX}>
              <input
                type="radio"
                name="lock-seen"
                checked={seen === (one === 'yes')}
                onChange={() => setSeen(one === 'yes')}
                className="size-5 shrink-0 accent-brass"
              />
              {w.seenOptions[one]}
            </label>
          ))}
        </fieldset>
      )}
      {replaces && (
        <Area
          id="lock-reason"
          label={w.reason}
          hint={w.reasonHint}
          maxLength={5000}
          value={reason}
          onChange={(e) => setReason(e.target.value)}
          error={form.errors['lock-reason']}
        />
      )}
      <div className="flex flex-wrap gap-2">
        <Button kind="quiet" label={w.cancel} data-sound="back" onClick={close} />
        <Button type="submit" label={w.lock} busy={form.busy} />
      </div>
    </form>
  );
}
