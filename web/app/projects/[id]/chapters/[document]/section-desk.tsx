'use client';

import dynamic from 'next/dynamic';
import Link from 'next/link';
import { useEffect, useState, useSyncExternalStore } from 'react';
import { Button } from '@/components/button';
import { Fault, Loading } from '@/components/states';
import { wordsIn } from '@/lib/blocks';
import type { DocumentApi } from '@/lib/documents';
import type { Saver } from '@/lib/saver';
import { showTime, words } from '@/lib/words';
import { LEVELS } from './check/found';
import { Clash } from './clash';
import { DraftPanel } from './draft-panel';
import { PutBack } from './lonely';
import { SaveState } from './save-state';
import type { Savers } from './use-savers';

const w = words.editor;

/** The editor is large, so only this page loads it, and only when a section is open. */
const TextEditor = dynamic(() => import('./text-editor').then((m) => m.TextEditor), {
  ssr: false,
  loading: () => <p className="note p-4">{w.wait}</p>,
});

type Shared = {
  id: string;
  project: string;
  document: string;
  savers: Savers;
  calls: DocumentApi;
  after: string | null;
  refresh: () => Promise<void>;
  choose: (id: string) => void;
  say: (text: string) => void;
};

export function SectionDesk(shared: Shared) {
  const { id, savers } = shared;
  const { open, closed } = savers;
  const [opened, setOpened] = useState<{ saver: Saver; returned?: string }>();
  const [error, setError] = useState<unknown>();
  const [turn, setTurn] = useState(0);
  // biome-ignore lint/correctness/useExhaustiveDependencies: each new turn asks again, and so does another page that closed.
  useEffect(() => {
    setError(undefined);
    // Answers come in the order of asking. None is left out: only one of them says that text returned.
    open(id).then((got) => setOpened((old) => (old?.saver === got.saver ? old : got)), setError);
  }, [id, open, turn, closed]);
  if (error) return <Fault error={error} again={() => setTurn(turn + 1)} />;
  if (!opened) return <Loading />;
  return <Section key={opened.returned} {...shared} {...opened} />;
}

function Section({
  saver,
  returned,
  project,
  document,
  savers,
  calls,
  after,
  refresh,
  choose,
  say,
  id,
}: Shared & { saver: Saver; returned?: string }) {
  const look = useSyncExternalStore(saver.watch, saver.now, saver.now);
  const [text, setText] = useState(saver.text);
  const [drafting, setDrafting] = useState(false);
  // biome-ignore lint/correctness/useExhaustiveDependencies: another text took its place.
  useEffect(() => setText(saver.text), [look.turn, saver]);
  const change = (more: Partial<typeof text>) => {
    const next = { ...saver.text, ...more };
    setText(next);
    saver.change(next);
  };

  if (look.gone) {
    return (
      <div role="alert" className="border-l-[3px] border-alert bg-panel p-6">
        <h2>{w.gone.title}</h2>
        <p className="mb-4">{w.gone.body}</p>
        <PutBack
          text={saver.text}
          after={after}
          calls={calls}
          forget={() => savers.forget(id)}
          done={async (made) => {
            await refresh();
            choose(made ?? '');
          }}
        />
      </div>
    );
  }
  if (look.clash) {
    return (
      <Clash
        project={project}
        mine={saver.text}
        theirs={look.clash}
        keep={async () => {
          await calls.saveVersion(w.clash.label);
          await saver.keepMine();
          await refresh();
        }}
        take={() => saver.takeTheirs()}
      />
    );
  }

  const signedOut = look.problem?.status === 401;
  return (
    <>
      {returned && <p className="mb-3 bg-panel p-3">{w.returned(showTime(returned))}</p>}
      {(look.state === 'failed' || !look.kept) && saver.dirty && (
        <div role="alert" className="mb-3 border-l-[3px] border-alert bg-panel p-3">
          <p>
            {signedOut ? w.signedOut : `${look.problem?.title ?? ''} ${look.problem?.detail ?? ''}`}
          </p>
          {!signedOut && <p>{look.kept ? w.kept : w.notKept}</p>}
          {signedOut ? (
            <Link href="/sign-in">{w.signIn}</Link>
          ) : (
            <Button label={w.again} kind="quiet" onClick={() => saver.flush()} className="mt-2" />
          )}
        </div>
      )}
      {drafting ? (
        <DraftPanel
          project={project}
          document={document}
          section={id}
          heading={text.heading}
          written={text.blocks.some((one) => one.kind !== 'paragraph' || !!wordsIn(one))}
          secure={savers.saveAll}
          say={say}
          close={() => setDrafting(false)}
        />
      ) : (
        <Button
          label={words.draft.open}
          kind="quiet"
          className="mb-3"
          onClick={() => setDrafting(true)}
        />
      )}
      <TextEditor
        key={look.turn}
        project={project}
        document={document}
        blocks={saver.text.blocks}
        looks={async (cites, opening) => {
          // The numbers come from the whole document, so BRAINS needs the other sections first.
          if (opening) await savers.saveAll();
          return calls.look(id, cites);
        }}
        label={w.text(text.heading)}
        change={(blocks) => change({ blocks })}
        secure={async () => {
          if (!(await savers.saveAll())) return say(words.versions.unsent);
          const { number } = await calls.saveVersion(null);
          await refresh();
          say(words.versions.saved(number));
        }}
        state={<SaveState look={look} />}
      >
        <div className="mb-4 flex flex-wrap items-start gap-x-4 border-b border-line pb-3">
          <textarea
            aria-label={w.heading}
            rows={1}
            maxLength={500}
            value={text.heading}
            placeholder={words.paper.noHeading}
            onChange={(e) => change({ heading: e.target.value.replaceAll('\n', ' ') })}
            onKeyDown={(e) => {
              if (e.key === 'Enter') e.preventDefault();
            }}
            className="field-sizing-content min-w-0 flex-1 basis-60 resize-none bg-transparent py-2 text-[1.375rem] leading-snug font-bold placeholder:font-normal placeholder:text-ink-soft"
          />
          {text.heading && (
            <label className="note flex min-h-12 items-center gap-2">
              {w.level}
              <select
                value={text.level}
                onChange={(e) => change({ level: Number(e.target.value) })}
                className="min-h-12 border border-line bg-paper px-2 text-ink"
              >
                {Object.keys(LEVELS).map((n) => (
                  <option key={n}>{n}</option>
                ))}
              </select>
            </label>
          )}
        </div>
      </TextEditor>
    </>
  );
}
