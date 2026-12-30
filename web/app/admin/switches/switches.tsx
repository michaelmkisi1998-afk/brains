'use client';

import { useQueryClient } from '@tanstack/react-query';
import { type ReactNode, useState } from 'react';
import { Button } from '@/components/button';
import { Area, type Errors } from '@/components/form';
import { useMe } from '@/components/frame';
import { Fault, Loading } from '@/components/states';
import { api, ask } from '@/lib/api';
import { HQ, type Switches } from '@/lib/hq';
import { words } from '@/lib/words';
import { Confirm } from '../confirm';
import { Head, useSaid } from '../parts';
import { useSummary } from '../summary';
import { useSwitches } from './use-switches';

const w = words.hq.switches;

/** One change that waits for a code. */
type Change = {
  name: keyof Switches;
  /** Nothing if it is still to be typed. */
  value?: string | boolean;
  title: string;
  body: string;
  button: string;
  danger?: boolean;
};

/** Every switch says what it is now, and has a button for each other position. */
export function Switchboard() {
  const [change, setChange] = useState<Change>();
  const { say, shown } = useSaid();
  const { data: me } = useMe();
  const { data, error, refetch } = useSwitches();
  const summary = useSummary();
  const people = summary.data?.researchers;
  if (!data || people === undefined) {
    return (
      <>
        <Head of="/admin/switches" />
        {(error ?? summary.error) ? (
          <Fault
            error={error ?? summary.error}
            again={() => Promise.all([refetch(), summary.refetch()])}
          />
        ) : (
          <Loading />
        )}
      </>
    );
  }
  const owner = !!me?.is_owner;
  const joining = w.new_accounts;
  const shut = data.maintenance;
  return (
    <>
      <Head of="/admin/switches">{w.line}</Head>
      {!owner && <p className="mb-4">{words.hq.ownerOnly}</p>}
      {shown}
      <ul className="border-t border-raised">
        <One title={joining.title} now={joining.states[data.new_accounts]}>
          {owner &&
            (['open', 'invitation', 'closed'] as const)
              .filter((to) => to !== data.new_accounts)
              .map((to) => (
                <Button
                  key={to}
                  kind="quiet"
                  label={joining.to[to]}
                  aria-label={`${joining.title}: ${joining.to[to]}`}
                  onClick={() =>
                    setChange({
                      name: 'new_accounts',
                      value: to,
                      title: `${joining.title}: ${joining.states[to].toLowerCase()}?`,
                      body: joining.effect[to](people),
                      button: joining.to[to],
                      danger: to === 'closed',
                    })
                  }
                />
              ))}
        </One>
        {(['imports', 'exports', 'ai'] as const).map((name) => {
          const on = data[name];
          const { title, effect } = w[name];
          const act = on ? w.turnOff : w.turnOn;
          return (
            <One key={name} title={title} now={on ? w.on : w.off} off={!on}>
              {owner && (
                <Button
                  kind="quiet"
                  label={act}
                  aria-label={`${act}: ${title}`}
                  onClick={() =>
                    setChange({
                      name,
                      value: !on,
                      title: `${title}: ${act.toLowerCase()}?`,
                      body: effect[on ? 'off' : 'on'](people),
                      button: act,
                      danger: on,
                    })
                  }
                />
              )}
            </One>
          );
        })}
        <One title={w.world.title} now={w.world.states[data.world]} note={w.world.note}>
          {owner &&
            (['full', 'light', 'still'] as const)
              .filter((to) => to !== data.world)
              .map((to) => (
                <Button
                  key={to}
                  kind="quiet"
                  label={w.world.to[to]}
                  aria-label={`${w.world.title}: ${w.world.to[to]}`}
                  onClick={() =>
                    setChange({
                      name: 'world',
                      value: to,
                      title: `${w.world.title}: ${w.world.states[to].toLowerCase()}?`,
                      body: w.world.effect,
                      button: w.world.to[to],
                    })
                  }
                />
              ))}
        </One>
        <One
          title={w.maintenance.title}
          now={shut ? w.maintenance.closed : w.maintenance.open}
          note={shut}
          off={!!shut}
        >
          {owner && (
            <>
              <Button
                kind="quiet"
                label={shut ? w.maintenance.change : w.maintenance.close}
                onClick={() =>
                  setChange({
                    name: 'maintenance',
                    title: shut ? w.maintenance.change : w.maintenance.ask,
                    body: w.maintenance.effect(people),
                    button: shut ? w.maintenance.change : w.maintenance.close,
                    danger: !shut,
                  })
                }
              />
              {shut && (
                <Button
                  kind="quiet"
                  label={w.maintenance.reopen}
                  onClick={() =>
                    setChange({
                      name: 'maintenance',
                      value: '',
                      title: `${w.maintenance.reopen}?`,
                      body: w.maintenance.reopenEffect(people),
                      button: w.maintenance.reopen,
                    })
                  }
                />
              )}
            </>
          )}
        </One>
      </ul>
      {change && (
        <AskSwitch
          change={change}
          first={shut}
          done={() => say(w.done)}
          close={() => setChange(undefined)}
        />
      )}
    </>
  );
}

function One({
  title,
  now,
  note,
  off = false,
  children,
}: {
  title: string;
  now: string;
  note?: string;
  off?: boolean;
  children: ReactNode;
}) {
  return (
    <li className="flex flex-wrap items-center justify-between gap-x-6 gap-y-3 border-b border-raised px-3 py-4">
      <div className="min-w-0 flex-1 basis-60">
        <h2 className="font-sans! text-body! normal-case!">{title}</h2>
        <p>
          <span aria-hidden="true" className={off ? 'text-alert' : 'text-clear'}>
            {off ? '▲' : '●'}{' '}
          </span>
          {now}
        </p>
        {note && <p className="text-small whitespace-pre-line text-dust">{note}</p>}
      </div>
      <div className="flex flex-wrap gap-2">{children}</div>
    </li>
  );
}

function AskSwitch({
  change,
  first,
  done,
  close,
}: {
  change: Change;
  first: string;
  done: () => void;
  close: () => void;
}) {
  const [message, setMessage] = useState(first);
  const store = useQueryClient();
  const typed = change.value === undefined;
  return (
    <Confirm
      title={change.title}
      body={change.body}
      button={change.button}
      danger={change.danger}
      check={(): Errors => (typed && !message.trim() ? { message: w.maintenance.none } : {})}
      send={async (code) => {
        const body = { code, value: change.value ?? message.trim() };
        await ask(
          api.PUT('/api/v1/hq/switches/{name}', { params: { path: { name: change.name } }, body }),
        );
        await Promise.all(
          [HQ, ['notices']].map((queryKey) => store.invalidateQueries({ queryKey })),
        );
      }}
      done={done}
      close={close}
    >
      {typed
        ? (form) => (
            <Area
              id="message"
              label={w.maintenance.message}
              hint={w.maintenance.messageHint}
              maxLength={500}
              value={message}
              onChange={(e) => setMessage(e.target.value)}
              error={form.errors.message}
            />
          )
        : undefined}
    </Confirm>
  );
}
