import { useCallback, useEffect, useState } from 'react';
import { StyleSheet, Text, View } from 'react-native';
import { dateHere } from '../../../web/lib/respond';
import { Refusal } from '../keep/call';
import { stamp } from '../keep/record';
import type { DraftLine, FormLine, RecordLine, Seat } from '../keep/store';
import { useLook } from '../look';
import { type Pair, words } from '../words';
import { useBase } from './base';
import { troubleOf } from './join';
import { askFirst, Body, Button, Card, Heading, Notice, Page, parts, Title } from './parts';

const w = words.home;
const REMINDED = 'reminded';
/** More than this, and the times in the records are misleading. */
const CLOCK_MINUTES = 5;

type Here = { seats: Seat[]; forms: FormLine[]; drafts: DraftLine[]; records: RecordLine[] };
const when = (at: string) => `${at.slice(0, 10)}, ${at.slice(11, 16)}`;

export function Home() {
  const base = useBase();
  const { phone, vault, turn, go, sync, syncing, changed } = base;
  const { store } = vault;
  const [here, setHere] = useState<Here>();
  const [reminded, setReminded] = useState<string>();
  const [wrong, setWrong] = useState(false);
  // biome-ignore lint/correctness/useExhaustiveDependencies: a new turn means that something changed.
  useEffect(() => {
    const read = async () => {
      const [seats, forms] = [await store.seats(), await store.forms()];
      setHere({ seats, forms, drafts: await store.drafts(), records: await store.records() });
      setReminded((await store.note(REMINDED)) ?? '');
    };
    read().catch(() => setWrong(true));
  }, [store, turn]);

  const start = useCallback(
    async (seat: string, form: string) => {
      try {
        const [id, now] = [phone.ciphers.id(), phone.now()];
        const { languages } = await store.definition(seat, form);
        const language = languages[0] ?? 'en';
        await store.start({ id, seat, form, language, started_at: stamp(now) });
        go({ name: 'form', draft: id });
      } catch {
        setWrong(true);
        changed();
      }
    },
    [phone, store, go, changed],
  );
  const discard = (draft: DraftLine) =>
    askFirst(w.discardDraft, w.keep, w.discard, () => {
      store
        .discardDraft(draft.id)
        .then((gone) => vault.remove(gone))
        .catch(() => setWrong(true))
        .finally(changed);
    });

  if (!here) return <Page>{wrong ? <Notice {...words.failed} tone="bad" /> : null}</Page>;
  const { seats, forms, drafts, records } = here;
  const waiting = records.filter((one) => !one.at_base && !one.reason);
  const attention = records.filter((one) => one.reason);
  const numbers: [Pair, number][] = [
    [w.states.here, waiting.length],
    [w.states.sending, records.filter((one) => one.at_base && !one.reason).length],
    [w.states.safe, forms.reduce((sum, form) => sum + form.cleared, 0)],
    [w.states.attention, attention.length],
  ];
  const today = dateHere(phone.now());
  const remind = records.length > 0 && reminded !== undefined && reminded !== today;
  const toSend = records.length > 0;

  return (
    <Page
      bottom={
        <Button
          main
          words={syncing ? w.syncing : toSend ? w.sync : w.nothingToSend}
          disabled={syncing}
          onPress={sync}
        />
      }
    >
      <Title words={words.base} />
      {remind && (
        <Notice title={words.reminder.title(records.length)} body={words.reminder.body} tone="bad">
          <Button
            words={words.reminder.seen}
            onPress={() => {
              setReminded(today);
              store.setNote(REMINDED, today).catch(() => setWrong(true));
            }}
          />
        </Notice>
      )}
      {wrong && <Notice {...words.failed} tone="bad" />}
      <Result clear={!records.length && !seats.some((seat) => seat.trouble)} />
      <Card>
        {numbers.map(([pair, n]) => (
          <Count key={pair[0]} pair={pair} n={n} />
        ))}
        {attention.length > 0 && (
          <Button words={w.look} onPress={() => go({ name: 'attention' })} />
        )}
      </Card>
      {seats.map((seat) => (
        <Study
          key={seat.id}
          seat={seat}
          forms={forms.filter((form) => form.seat === seat.id)}
          start={start}
        />
      ))}
      {drafts.length > 0 && (
        <Card>
          <Title words={w.drafts} />
          {drafts.map((draft) => {
            const about = w.draft(draft.title, when(draft.started_at));
            return (
              <View key={draft.id} style={style.draft}>
                <Body>{about}</Body>
                <Button
                  words={w.goOn}
                  about={about}
                  onPress={() => go({ name: 'form', draft: draft.id })}
                />
                <Button words={w.discard} about={about} onPress={() => discard(draft)} />
              </View>
            );
          })}
        </Card>
      )}
      <Button words={w.addStudy} onPress={() => go({ name: 'join' })} />
    </Page>
  );
}

function Count({ pair: [word, plain], n }: { pair: Pair; n: number }) {
  const look = useLook();
  return (
    <View accessible accessibilityLabel={`${word}, ${plain}: ${n}`} style={style.count}>
      <View style={style.grow}>
        <Text style={[parts.heading, { color: look.text }]}>{word}</Text>
        <Text style={[parts.small, { color: look.soft }]}>{plain}</Text>
      </View>
      <Text style={[parts.title, { color: look.text }]}>{n}</Text>
    </View>
  );
}

function Study({
  seat,
  forms,
  start,
}: {
  seat: Seat;
  forms: FormLine[];
  start: (seat: string, form: string) => void;
}) {
  const { locked } = seat;
  // Other trouble that came later must not hide why nothing can start.
  const why = locked && locked !== seat.trouble?.type ? words.trouble[locked] : undefined;
  const last = seat.synced_at ? w.synced(when(seat.synced_at)) : w.never;
  const about = `${w.operator(seat.operator)}. ${last}`;
  // One that is closed and was never used here is only in the way.
  const shown = forms.filter((form) => form.open || form.done);
  return (
    <Card>
      <Heading>{seat.study}</Heading>
      <Body tone="soft">{about}</Body>
      {why && <Notice {...why} tone="bad" />}
      {seat.trouble && <Notice {...troubleOf(new Refusal(0, seat.trouble))} tone="bad" />}
      {seat.state === 'stopped' && <Notice {...words.stopped} tone="bad" />}
      {!!seat.maintenance && <Notice title={words.maintenance} body={seat.maintenance} />}
      {!shown.length && <Body>{w.noForms}</Body>}
      {shown.map((form) => (
        <View key={form.id} style={style.draft}>
          <Heading>{form.title}</Heading>
          <Body tone="soft">{w.done(form.done, form.target)}</Body>
          {form.open && form.ready && !locked ? (
            <Button
              words={w.start}
              about={w.startOf(form.title)}
              onPress={() => start(seat.id, form.id)}
            />
          ) : (
            <Body>{form.open && !locked ? w.notReady : w.closed}</Body>
          )}
        </View>
      ))}
    </Card>
  );
}

/** How the last sync ended. */
function Result({ clear }: { clear: boolean }) {
  const { outcome, syncing, phone } = useBase();
  if (syncing || !outcome) return null;
  if (outcome === 'failed') return <Notice {...words.sync.failed} tone="bad" />;
  const { offline, checking, wait, clock } = outcome;
  const until = new Date(phone.now().getTime() + wait * 1000);
  return (
    <>
      {clock !== null && Math.abs(clock) >= CLOCK_MINUTES && (
        <Notice {...words.sync.clock(clock)} tone="bad" />
      )}
      {offline ? (
        <Notice {...words.sync.offline} />
      ) : wait > 0 ? (
        <Notice {...words.sync.wait(when(stamp(until)))} />
      ) : checking ? (
        <Notice {...words.sync.checking} />
      ) : (
        clear && <Notice {...words.sync.safe} tone="good" />
      )}
    </>
  );
}

const style = StyleSheet.create({
  count: { flexDirection: 'row', alignItems: 'center', gap: 12 },
  grow: { flex: 1 },
  draft: { gap: 8, paddingTop: 8 },
});
