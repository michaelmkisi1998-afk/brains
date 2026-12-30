'use client';

import { keepPreviousData, useQuery } from '@tanstack/react-query';
import { useRouter } from 'next/navigation';
import { type ReactNode, useRef, useState, useSyncExternalStore } from 'react';
import { Notice } from '@/components/area-head';
import { Button, Titled } from '@/components/button';
import { useAddress } from '@/components/documents';
import type { Say } from '@/components/said';
import { Desk } from '@/lib/form-desk';
import { findItem, findKey, toText } from '@/lib/form-model';
import { formKey, formPath, formsApi } from '@/lib/forms';
import type { Part } from '@/lib/research';
import { showClock, showTime, words } from '@/lib/words';
import { type Bench, WHOLE } from './bench';
import { Clash } from './clash';
import { LineUp } from './line-up';
import { Preview } from './preview';
import type { FormSaver, OpenForm } from './use-form';
import { Workbench } from './workbench';

const w = words.forms;
type View = 'list' | 'edit' | 'preview';
const VIEWS: View[] = ['list', 'edit', 'preview'];

const isPhone = () => window.matchMedia('(width < 40rem) and (pointer: coarse)').matches;

export function Builder({
  project,
  open: { shown, saver, returned },
  parts,
  say,
  said,
}: {
  project: string;
  open: OpenForm & { saver: FormSaver };
  parts: Part[];
  say: Say;
  said: ReactNode;
}) {
  const [desk] = useState(() => new Desk(saver));
  const { model, canUndo, canRedo } = useSyncExternalStore(desk.watch, desk.now, desk.now);
  const look = useSyncExternalStore(saver.watch, saver.now, saver.now);
  const { get } = useAddress();
  const router = useRouter();
  const [tools] = useState(() => !isPhone());
  const [first] = useState(() => {
    const section = model.sections[Number(get('section')) - 1];
    return findKey(model, get('question') ?? '')?.id ?? section?.id;
  });
  const [chosen, setChosen] = useState(first ?? WHOLE);
  const [view, setView] = useState<View>(first ? 'edit' : 'list');
  const [leaving, setLeaving] = useState(false);
  const number = shown.draft?.number ?? 1;

  // The server says what is wrong, each time that it has a new text. No rule stands here twice.
  const check = useQuery({
    queryKey: [...formKey(project, shown.id), 'check', saver.version],
    queryFn: () => formsApi(project).check(shown.id),
    enabled: look.state === 'saved',
    placeholderData: keepPreviousData,
  });
  const findings = [...(check.data?.problems ?? []), ...(check.data?.advice ?? [])];

  const here =
    chosen === WHOLE ||
    findItem(model, chosen) ||
    model.sections.some((section) => section.id === chosen)
      ? chosen
      : WHOLE;
  // "Undo" beside a message takes back the change that it tells about, and never a later one.
  const offered = useRef(false);
  function after(work: () => void) {
    if (offered.current) say('');
    offered.current = false;
    work();
  }
  const change: Bench['change'] = (edit, tag) => after(() => desk.change(edit, tag));
  const undo = () => after(desk.undo);
  const bench: Bench = {
    ...{ project, model, change, tools, chosen: here, say, findings, parts },
    published: shown.published.length > 0,
    offerUndo: (text) => {
      offered.current = true;
      say(text, { more: <Button kind="quiet" label={w.undo} onClick={undo} /> });
    },
    choose: (id) => {
      setChosen(id);
      setView('edit');
    },
  };
  async function deploy() {
    setLeaving(true);
    if (await saver.flush()) return router.push(formPath(project, shown.id, '/check'));
    setLeaving(false);
    say(w.unsent, { bad: true });
  }
  if (look.clash) {
    return (
      <>
        <h1>{shown.title}</h1>
        <Clash
          mine={toText(model)}
          theirs={look.clash.text}
          keep={() => saver.keepMine()}
          take={() => saver.takeTheirs()}
        />
      </>
    );
  }
  const area = (name: View) =>
    `min-w-0 ${view === name ? '' : '@max-5xl:hidden'} ${name === 'edit' ? '' : '@5xl:sticky @5xl:top-4 @5xl:self-start'}`;
  return (
    <>
      <header className="mb-4 flex flex-wrap items-start justify-between gap-x-6 gap-y-2">
        <div className="min-w-0 flex-1 basis-72">
          <h1>{model.title}</h1>
          <p className="text-dust">
            {w.kinds[shown.kind][0]} · {w.reading.draft(number)}
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <SaveState look={look} />
          {(canUndo || canRedo) && (
            <Button
              kind="quiet"
              label={w.undo}
              aria-disabled={!canUndo}
              className={canUndo ? '' : 'opacity-60'}
              onClick={undo}
            />
          )}
          {canRedo && <Button kind="quiet" label={w.redo} onClick={() => after(desk.redo)} />}
          <Button label={w.deploy} busy={leaving} onClick={deploy} />
        </div>
      </header>
      {said}
      {returned && <Notice role="status">{w.returned(showTime(returned))}</Notice>}
      {look.gone && (
        <Notice tone="alert" role="alert">
          {w.gone}
        </Notice>
      )}
      {look.problem && (
        <Notice tone="alert" role="alert">
          <p className="font-semibold text-alert">{look.problem.title}</p>
          <p>{look.problem.detail}</p>
          <p>{look.kept ? w.kept : w.notKept}</p>
          <Button kind="quiet" className="mt-3" label={w.again} onClick={() => saver.flush()} />
        </Notice>
      )}
      {!look.kept && !look.problem && <Notice tone="alert">{w.notKept}</Notice>}
      {!tools && <p className="mb-4 text-small text-dust">{w.phone}</p>}
      {/* By the size of the text too, so that large letters never squeeze three areas together. */}
      <div className="@container">
        <fieldset className="mb-4 grid grid-cols-3 border border-line @5xl:hidden">
          <legend className="sr-only">{w.areas.show}</legend>
          {VIEWS.map((one) => (
            <label
              key={one}
              className="relative flex min-h-12 cursor-pointer items-center justify-center px-1 text-center has-checked:bg-raised has-checked:text-brass has-focus-visible:outline-3 has-focus-visible:outline-brass"
            >
              <input
                type="radio"
                name="area"
                checked={view === one}
                onChange={() => setView(one)}
                className="absolute inset-0 cursor-pointer opacity-0"
              />
              {w.areas.short[one]}
            </label>
          ))}
        </fieldset>
        <div className="grid gap-6 @5xl:grid-cols-[17rem_minmax(0,1fr)_20rem] @6xl:grid-cols-[20rem_minmax(0,1fr)_22rem]">
          <section aria-labelledby="line-up" className={area('list')}>
            <h2 id="line-up" className="mb-2">
              <Titled of={w.areas.list} />
            </h2>
            <LineUp {...bench} />
          </section>
          <section aria-labelledby="workbench" className={area('edit')}>
            <h2 id="workbench" className="mb-2">
              <Titled of={w.areas.edit} />
            </h2>
            <Workbench {...bench} />
          </section>
          <section aria-labelledby="field-view" className={area('preview')}>
            <h2 id="field-view" className="mb-2">
              <Titled of={w.areas.preview} />
            </h2>
            <Preview form={toText(model)} chosen={findItem(model, here)?.item.key} />
          </section>
        </div>
      </div>
    </>
  );
}

const SIGN = { saved: '✓', saving: '…', offline: '○', failed: '▲' };
const COLOUR = {
  saved: 'text-clear',
  saving: 'text-brass',
  offline: 'text-brass',
  failed: 'text-alert',
};
function SaveState({ look: { state, savedAt } }: { look: FormSaver['look'] }) {
  return (
    <p
      role="status"
      data-state={state}
      className="flex min-h-12 items-center gap-2 px-2 text-small"
    >
      <span aria-hidden="true" className={COLOUR[state]}>
        {SIGN[state]}
      </span>
      {state === 'saved' ? w.states.saved(showClock(savedAt)) : w.states[state]}
    </p>
  );
}
