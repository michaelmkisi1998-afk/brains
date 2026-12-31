'use client';

import { useQueryClient } from '@tanstack/react-query';
import { useState } from 'react';
import { Button, Titled } from '@/components/button';
import { type Errors, Field } from '@/components/form';
import { api, ask, type Me, Refusal } from '@/lib/api';
import { HQ, type Person } from '@/lib/hq';
import { words } from '@/lib/words';
import { Confirm } from '../../confirm';
import { useSaid } from '../../parts';
import { useProjects } from './projects';

const w = words.hq.person;
const ONE = '/api/v1/hq/people/{person_id}';
type Asked = 'ban' | 'remove' | 'admin';

/** What this admin can do to this person. The server decides, and this hides what it refuses. */
export function Actions({ person, me }: { person: Person; me: Me }) {
  const [asked, setAsked] = useState<Asked>();
  const [busy, setBusy] = useState('');
  const { say, shown } = useSaid();
  const store = useQueryClient();
  const params = { path: { person_id: person.id } };
  const { status } = person;
  const operator = person.kind === 'operator';

  const fixed =
    status === 'closed'
      ? words.hq.people.statuses.closed
      : person.is_owner
        ? w.theOwner
        : person.id === me.id
          ? w.yourself
          : person.is_admin && !me.is_owner
            ? w.anAdmin
            : '';

  /** Those that can be undone, or do no harm, happen at once. */
  async function run(name: string, work: () => Promise<unknown>, done: string) {
    setBusy(name);
    try {
      await work();
      say(done);
    } catch (error) {
      if (!(error instanceof Refusal)) throw error;
      say(error.inFull, { bad: true });
    } finally {
      await store.invalidateQueries({ queryKey: HQ });
      setBusy('');
    }
  }
  const at = (name: string, label: string | readonly [string, string], work: () => void) => (
    <Button key={name} kind="quiet" label={label} busy={busy === name} onClick={work} />
  );
  const buttons = [
    status === 'active' && at('ban', w.ban, () => setAsked('ban')),
    status === 'banned' &&
      at('undo-ban', w.undoBan, () =>
        run(
          'undo-ban',
          () => ask(api.POST(`${ONE}/undo-ban`, { params })),
          operator ? w.operatorBan.undone : w.unbanned,
        ),
      ),
    !operator &&
      status !== 'removed' &&
      at('sign-out', w.signOut, () =>
        run('sign-out', () => ask(api.POST(`${ONE}/sign-out`, { params })), w.signedOut),
      ),
    !operator &&
      status === 'active' &&
      at('reset', w.reset, () =>
        run('reset', () => ask(api.POST(`${ONE}/password-reset`, { params })), w.resetSent),
      ),
    !operator &&
      me.is_owner &&
      status === 'active' &&
      at('admin', person.is_admin ? w.endAdmin : w.makeAdmin, () => setAsked('admin')),
    me.is_owner && status !== 'removed' && at('remove', w.remove, () => setAsked('remove')),
    me.is_owner &&
      status === 'removed' &&
      at('undo-remove', w.undoRemove, () =>
        run(
          'undo-remove',
          () => ask(api.POST(`${ONE}/undo-remove`, { params })),
          operator ? w.operatorRemove.back : w.broughtBack,
        ),
      ),
  ];
  const shared = { person, say, close: () => setAsked(undefined) };
  return (
    <section className="mt-8 border-t border-raised pt-6">
      <h2 className="mb-3">
        <Titled of={w.actions} />
      </h2>
      {shown}
      {operator && !fixed && <p className="mb-3 max-w-prose">{w.operatorLine}</p>}
      {fixed ? <p>{fixed}</p> : <div className="flex flex-wrap gap-2">{buttons}</div>}
      {asked === 'ban' && <AskBan {...shared} />}
      {asked === 'remove' && <AskRemove {...shared} />}
      {asked === 'admin' && <AskAdmin {...shared} />}
    </section>
  );
}

type Asking = { person: Person; say: (text: string) => void; close: () => void };

function Reason(p: { value: string; change: (text: string) => void; form: { errors: Errors } }) {
  return (
    <Field
      id="reason"
      label={w.banAsk.reason}
      hint={w.banAsk.reasonHint}
      maxLength={500}
      value={p.value}
      onChange={(e) => p.change(e.target.value)}
      error={p.form.errors.reason}
    />
  );
}
const noReason = (reason: string): Errors =>
  reason.trim().length < 3 ? { reason: w.noReason } : {};
const nameOf = (person: Person) => person.full_name ?? words.hq.unknown;

function useRefresh() {
  const store = useQueryClient();
  return () => store.invalidateQueries({ queryKey: HQ });
}

function AskBan({ person, say, close }: Asking) {
  const [reason, setReason] = useState('');
  const [show, setShow] = useState(false);
  const refresh = useRefresh();
  const says = person.kind === 'operator' ? w.operatorBan : w.banAsk;
  return (
    <Confirm
      danger
      title={w.banAsk.title(nameOf(person))}
      body={says.body}
      button={w.banAsk.button}
      check={() => noReason(reason)}
      send={async (code) => {
        const body = { code, reason, show_reason: show };
        await ask(api.POST(`${ONE}/ban`, { params: { path: { person_id: person.id } }, body }));
        await refresh();
      }}
      done={() => say(says.done)}
      close={close}
    >
      {(form) => (
        <>
          <Reason value={reason} change={setReason} form={form} />
          <label className="mb-4 flex min-h-12 cursor-pointer items-center gap-3">
            <input
              type="checkbox"
              className="size-5 shrink-0 accent-brass"
              checked={show}
              onChange={(e) => setShow(e.target.checked)}
            />
            {w.banAsk.show}
          </label>
        </>
      )}
    </Confirm>
  );
}

function AskRemove({ person, say, close }: Asking) {
  const [name, setName] = useState('');
  const [reason, setReason] = useState('');
  const refresh = useRefresh();
  const operator = person.kind === 'operator';
  const { data } = useProjects(person.id, !operator);
  // Kept from the start, because the person changes while the box is still closing.
  const [banned] = useState(person.status === 'banned');
  return (
    <Confirm
      danger
      title={w.removeAsk.title(nameOf(person))}
      body={
        operator
          ? w.operatorRemove.body
          : w.removeAsk.body(data ? w.projectsCount(data.length) : w.itsProjects)
      }
      button={w.removeAsk.button}
      check={() => ({
        ...(name.trim() ? {} : { 'full-name': w.removeAsk.noName }),
        ...noReason(reason),
      })}
      send={async (code) => {
        const body = { code, reason, full_name: name };
        await ask(api.POST(`${ONE}/remove`, { params: { path: { person_id: person.id } }, body }));
        await refresh();
      }}
      done={() => say(w.removeAsk.done)}
      close={close}
    >
      {(form) => (
        <>
          {banned && (
            <p className="font-semibold">
              {operator ? w.operatorRemove.endsBan : w.removeAsk.endsBan}
            </p>
          )}
          <Field
            id="full-name"
            label={w.removeAsk.name(nameOf(person))}
            autoComplete="off"
            maxLength={200}
            value={name}
            onChange={(e) => setName(e.target.value)}
            error={form.errors['full-name']}
          />
          <Reason value={reason} change={setReason} form={form} />
        </>
      )}
    </Confirm>
  );
}

function AskAdmin({ person, say, close }: Asking) {
  const refresh = useRefresh();
  // Kept from the start, because the person changes while the box is still closing.
  const [admin] = useState(!person.is_admin);
  const text = admin ? w.adminAsk : w.endAsk;
  return (
    <Confirm
      danger={!admin}
      title={text.title(nameOf(person))}
      body={text.body}
      button={text.button}
      send={async (code) => {
        await ask(
          api.POST(`${ONE}/admin`, {
            params: { path: { person_id: person.id } },
            body: { code, admin },
          }),
        );
        await refresh();
      }}
      done={() => say(text.done)}
      close={close}
    />
  );
}
