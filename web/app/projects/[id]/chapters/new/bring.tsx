'use client';

import { useQueryClient } from '@tanstack/react-query';
import Link from 'next/link';
import { useRouter } from 'next/navigation';
import { useCallback, useEffect, useRef, useState } from 'react';
import { Button, Titled } from '@/components/button';
import { Choice, type Errors, Field, Problems, useSend } from '@/components/form';
import { Frame } from '@/components/frame';
import { Refusal } from '@/lib/api';
import { drop, type Upload } from '@/lib/device-store';
import { checkPath, type Kind } from '@/lib/documents';
import { play } from '@/lib/sound';
import {
  type Ending,
  faultIn,
  finish,
  type Progress,
  titleFrom,
  unfinished,
  upload,
} from '@/lib/upload';
import { words } from '@/lib/words';
import { DropArea } from './drop-area';
import { Steps } from './steps';

const w = words.upload;

export function Bring({ project }: { project: string }) {
  return (
    <Frame>
      {(me) => (
        <div className="max-w-2xl">
          <p className="mb-2">
            <Link href={`/projects/${project}`}>{words.project.briefing[1]}</Link>
          </p>
          <h1>{w.title}</h1>
          <p className="mb-6 text-dust">{w.line}</p>
          <Desk project={project} user={me.id} />
        </div>
      )}
    </Frame>
  );
}

type Going = { name: string; progress: Progress };
const START: Progress = { step: 'sending', sent: 0, all: 0, waiting: false, twice: false };

function Desk({ project, user }: { project: string; user: string }) {
  const [file, setFile] = useState<File>();
  const [title, setTitle] = useState('');
  const [kind, setKind] = useState<Kind>('proposal');
  const [going, setGoing] = useState<Going>();
  const [refused, setRefused] = useState<{ why: string; code?: string }>();
  const [cut, setCut] = useState<Upload>();
  const [elsewhere, setElsewhere] = useState<Upload[]>([]);
  const [looked, setLooked] = useState(false);
  const box = useRef<HTMLDivElement>(null);
  const sending = useRef<AbortController>(null);
  const router = useRouter();
  const store = useQueryClient();

  /** Runs one upload to its end, and shows how far it is. */
  const follow = useCallback(
    async (
      name: string,
      work: (show: (p: Partial<Progress>) => void, signal: AbortSignal) => Promise<Ending>,
      cancel: AbortController,
    ) => {
      setRefused(undefined);
      setCut(undefined);
      setGoing({ name, progress: START });
      const show = (more: Partial<Progress>) =>
        setGoing((old) => old && { ...old, progress: { ...old.progress, ...more } });
      try {
        const end = await work(show, cancel.signal);
        if (cancel.signal.aborted) return undefined;
        if ('document' in end) {
          play('comms');
          await store.invalidateQueries({ queryKey: ['projects', project, 'documents'] });
          router.push(checkPath(project, end.document.id));
          return end; // The steps stay on screen until the next page is there.
        }
        if ('refused' in end) setRefused({ why: end.refused });
        setGoing(undefined);
        return end;
      } catch (error) {
        if (cancel.signal.aborted) return undefined;
        setGoing(undefined);
        if (error instanceof Refusal) {
          setRefused({ why: error.inFull, code: error.code });
        } else {
          setRefused({ why: w.unreadable });
        }
        return undefined;
      }
    },
    [project, router, store],
  );

  /** Takes up an upload where it is now. */
  const goOn = useCallback(
    async (one: Upload, cancel: AbortController) => {
      setTitle(one.title);
      setKind(one.kind as Kind);
      const end = await follow(one.name, (show, signal) => finish(one, { show, signal }), cancel);
      if (end && 'cut' in end) setCut(one);
    },
    [follow],
  );

  // The page may have been closed in the middle of an upload.
  useEffect(() => {
    const cancel = new AbortController();
    (async () => {
      const found = await unfinished(project, user);
      if (cancel.signal.aborted) return;
      setElsewhere(found.elsewhere);
      const [last] = found.here;
      setLooked(true);
      if (!last) return;
      await goOn(last, cancel);
    })();
    return () => cancel.abort();
  }, [project, user, goOn]);

  // Someone who went to another page must not be pulled away from it later.
  useEffect(() => () => sending.current?.abort(), []);

  useEffect(() => {
    if (!refused) return;
    box.current?.focus();
    play('error');
  }, [refused]);

  const form = useSend(
    () => {
      const errors: Errors = {};
      const fault = file && faultIn(file);
      if (!file) errors.file = w.noFile;
      else if (fault) errors.file = w[fault];
      if (file && !title.trim()) errors.title = w.noTitle;
      return errors;
    },
    async () => {
      if (!file) return;
      sending.current = new AbortController();
      const plan = { user, project, title: title.trim(), kind };
      follow(
        file.name,
        async (show, signal) => {
          const end = await upload(file, plan, { show, signal });
          if (cut) await drop('uploads', cut.key).catch(() => {});
          return end;
        },
        sending.current,
      );
    },
  );

  const choose = (chosen: File) => {
    setFile(chosen);
    setRefused(undefined);
    if (!title.trim() || (file && title === titleFrom(file.name))) {
      setTitle(titleFrom(chosen.name).slice(0, 500));
    }
  };

  if (!looked) return null;
  if (going) return <Steps name={going.name} progress={going.progress} />;
  const fault = file && faultIn(file);
  return (
    <form noValidate onSubmit={form.submit}>
      <Problems form={form} />
      {refused && (
        <div
          ref={box}
          tabIndex={-1}
          role="alert"
          className="mb-6 border-l-[3px] border-alert bg-raised p-4"
        >
          <p className="font-semibold text-alert">{w.refused}</p>
          <p>{refused.why}</p>
          {refused.code && (
            <p className="text-small text-dust">
              {words.errors.code}: {refused.code}
            </p>
          )}
        </div>
      )}
      {cut && (
        <div role="status" className="mb-6 border-l-[3px] border-brass bg-raised p-4">
          <p className="mb-3">{w.cut(cut.name)}</p>
          <Button
            label={w.forget}
            kind="quiet"
            onClick={async () => {
              await drop('uploads', cut.key).catch(() => {});
              setCut(undefined);
            }}
          />
        </div>
      )}
      {!cut && elsewhere.length > 0 && (
        <section className="mb-6 bg-panel p-4">
          <h2>
            <Titled of={w.elsewhere} />
          </h2>
          <p className="text-small text-dust">{w.elsewhereHint}</p>
          <ul>
            {elsewhere.map((one) => (
              <li key={one.key} className="mt-3 flex flex-wrap items-center justify-between gap-3">
                <span className="min-w-0">{one.name}</span>
                <Button
                  label={w.goOn}
                  aria-label={w.goOnWith(one.name)}
                  kind="quiet"
                  onClick={() => {
                    sending.current = new AbortController();
                    goOn(one, sending.current);
                  }}
                />
              </li>
            ))}
          </ul>
        </section>
      )}
      <DropArea file={file} choose={choose} error={fault ? w[fault] : form.errors.file} />
      {file && !fault && (
        <>
          <Field
            id="title"
            label={w.name}
            hint={w.nameHint}
            maxLength={500}
            value={title}
            onChange={(e) => setTitle(e.target.value)}
            error={form.errors.title}
          />
          <Choice
            id="kind"
            label={<span className="font-semibold">{w.kind}</span>}
            options={words.kinds}
            value={kind}
            onChange={(e) => setKind(e.target.value as Kind)}
          />
        </>
      )}
      <Button type="submit" label={w.button} busy={form.busy} />
    </form>
  );
}
