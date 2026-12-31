import { useEffect, useState } from 'react';
import type { RecordLine } from '../keep/store';
import { words } from '../words';
import { useBase } from './base';
import { askFirst, Body, Button, Card, Heading, Notice, Page, Title } from './parts';

const w = words.attention;

/** Records that cannot be sent as they are. Only a person may delete one, after a warning. */
export function Attention() {
  const { vault, turn, go, sync, changed } = useBase();
  const { store } = vault;
  const [records, setRecords] = useState<RecordLine[]>();
  const [wrong, setWrong] = useState(false);
  // biome-ignore lint/correctness/useExhaustiveDependencies: a new turn means that something changed.
  useEffect(() => {
    store.records().then(
      (all) => setRecords(all.filter((one) => one.reason)),
      () => setWrong(true),
    );
  }, [store, turn]);
  const act = (work: Promise<unknown>) =>
    work.then(
      () => setWrong(false),
      () => setWrong(true),
    );
  const destroy = (one: RecordLine) =>
    askFirst(w.warning[one.at_base ? 'files' : 'whole'], words.home.keep, w.destroy, () => {
      act(store.discardRecord(one.id).then((gone) => vault.remove(gone))).then(changed);
    });

  return (
    <Page bottom={<Button words={[w.back, words.base[1]]} onPress={() => go({ name: 'home' })} />}>
      <Title words={w.title} />
      {wrong && <Notice {...words.failed} tone="bad" />}
      {records?.length === 0 && <Notice title={w.none[0]} body={w.none[1]} tone="good" />}
      {records?.map((one) => {
        const about = w.finished(one.title, one.finished_at.slice(0, 16).replace('T', ', '));
        return (
          <Card key={one.id}>
            <Heading>{about}</Heading>
            <Body>{w.reasons[one.reason ?? ''] ?? w.reasons.refused}</Body>
            <Button
              words={w.again}
              about={about}
              onPress={() => act(store.tryAgain(one.id)).then(sync)}
            />
            <Button words={w.destroy} about={about} onPress={() => destroy(one)} />
          </Card>
        );
      })}
    </Page>
  );
}
