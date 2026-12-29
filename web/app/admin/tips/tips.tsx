'use client';

import { useQuery, useQueryClient } from '@tanstack/react-query';
import { useState } from 'react';
import { Button } from '@/components/button';
import { Area, type Errors, Field, Problems, useSend } from '@/components/form';
import { Fault, Loading } from '@/components/states';
import { api, ask, Refusal } from '@/lib/api';
import { HQ, type Tip } from '@/lib/hq';
import { words } from '@/lib/words';
import { Head, useSaid } from '../parts';

const w = words.hq.tips;
const KEY = [...HQ, 'tips'];
const ONE = '/api/v1/hq/tips/{tip_id}';
type Text = Omit<Tip, 'id'>;
const textOf = ({ text_en, text_sw, position, is_on }: Tip): Text => ({
  text_en,
  text_sw,
  position,
  is_on,
});

export function TipList() {
  const [open, setOpen] = useState<Tip | 'new'>();
  const [busy, setBusy] = useState(false);
  const { say, shown } = useSaid();
  const store = useQueryClient();
  const { data, error, refetch } = useQuery({
    queryKey: KEY,
    queryFn: () => ask(api.GET('/api/v1/hq/tips')),
  });
  const keep = (list: { items: Tip[] }) => {
    store.setQueryData(KEY, list);
    store.invalidateQueries({ queryKey: ['notices'] });
  };
  const add = async (text: Text) => keep(await ask(api.POST('/api/v1/hq/tips', { body: text })));
  async function run(work: () => Promise<void>) {
    if (busy) return;
    setBusy(true);
    try {
      await work();
    } catch (problem) {
      if (!(problem instanceof Refusal)) throw problem;
      refetch();
      say(problem.inFull, { bad: true });
    } finally {
      setBusy(false);
    }
  }
  const remove = (tip: Tip) =>
    run(async () => {
      keep(await ask(api.DELETE(ONE, { params: { path: { tip_id: tip.id } } })));
      const undo = () =>
        run(async () => {
          await add(textOf(tip));
          say(w.saved);
        });
      say(w.removed, { more: <Button label={w.undo} kind="quiet" onClick={undo} /> });
    });
  const last = data?.items.at(-1)?.position ?? 0;
  return (
    <>
      <Head of="/admin/tips">{w.line}</Head>
      {shown}
      {data && open !== 'new' && (
        <Button label={w.add} kind={open ? 'quiet' : 'main'} onClick={() => setOpen('new')} />
      )}
      {open === 'new' && (
        <Write
          first={{ text_en: '', text_sw: null, position: Math.min(last + 1, 10_000), is_on: true }}
          save={add}
          done={() => say(w.saved)}
          close={() => setOpen(undefined)}
        />
      )}
      {error ? <Fault error={error} again={refetch} /> : !data && <Loading />}
      {data?.items.length === 0 && <p className="mt-6">{w.none}</p>}
      <ol className="mt-6 max-w-4xl border-t border-raised">
        {data?.items.map((tip) => (
          <li key={tip.id} className="border-b border-raised py-3">
            {open !== 'new' && open?.id === tip.id ? (
              <Write
                first={textOf(tip)}
                save={async (body) =>
                  keep(await ask(api.PUT(ONE, { params: { path: { tip_id: tip.id } }, body })))
                }
                done={() => say(w.saved)}
                close={() => setOpen(undefined)}
              />
            ) : (
              <div className="flex flex-wrap items-start justify-between gap-x-6 gap-y-2">
                <div className="min-w-0 flex-1 basis-60">
                  <p>{tip.text_en}</p>
                  {tip.text_sw && (
                    <p lang="sw" className="text-dust">
                      {tip.text_sw}
                    </p>
                  )}
                  <p className="text-small text-dust">
                    <span aria-hidden="true">{tip.is_on ? '●' : '○'} </span>
                    {tip.is_on ? w.on : w.off} · {w.place}: {tip.position}
                  </p>
                </div>
                <div className="flex flex-wrap gap-2">
                  <Button
                    kind="quiet"
                    label={w.change}
                    aria-label={`${w.change}: ${tip.text_en}`}
                    onClick={() => setOpen(tip)}
                  />
                  <Button
                    kind="quiet"
                    label={w.remove}
                    aria-label={`${w.remove}: ${tip.text_en}`}
                    onClick={() => remove(tip)}
                  />
                </div>
              </div>
            )}
          </li>
        ))}
      </ol>
    </>
  );
}

function Write({
  first,
  save,
  done,
  close,
}: {
  first: Text;
  save: (text: Text) => Promise<void>;
  done: () => void;
  close: () => void;
}) {
  const [english, setEnglish] = useState(first.text_en);
  const [swahili, setSwahili] = useState(first.text_sw ?? '');
  const [place, setPlace] = useState(String(first.position));
  const [on, setOn] = useState(first.is_on);
  const position = Number(place);
  const form = useSend(
    () => {
      const errors: Errors = {};
      if (!english.trim()) errors.english = w.noText;
      if (!place.trim() || !Number.isInteger(position) || position < 0 || position > 10_000) {
        errors.place = w.placeWrong;
      }
      return errors;
    },
    async () => {
      await save({ text_en: english, text_sw: swahili.trim() || null, position, is_on: on });
      close();
      done();
    },
  );
  return (
    <form noValidate onSubmit={form.submit} className="max-w-2xl bg-panel p-4">
      <Problems form={form} />
      <Area
        id="english"
        label={w.english}
        hint={w.hint}
        maxLength={200}
        rows={2}
        autoFocus
        value={english}
        onChange={(e) => setEnglish(e.target.value)}
        error={form.errors.english}
      />
      <Area
        id="swahili"
        lang="sw"
        label={`${w.swahili} (${words.optional})`}
        maxLength={200}
        rows={2}
        value={swahili}
        onChange={(e) => setSwahili(e.target.value)}
      />
      <Field
        id="place"
        label={w.place}
        inputMode="numeric"
        value={place}
        onChange={(e) => setPlace(e.target.value)}
        error={form.errors.place}
      />
      <label className="mb-4 flex min-h-12 cursor-pointer items-center gap-3">
        <input
          type="checkbox"
          className="size-5 shrink-0 accent-brass"
          checked={on}
          onChange={(e) => setOn(e.target.checked)}
        />
        {w.show}
      </label>
      <div className="flex flex-wrap gap-2">
        <Button type="submit" label={w.save} busy={form.busy} />
        <Button label={words.hq.cancel} kind="quiet" data-sound="back" onClick={close} />
      </div>
    </form>
  );
}
