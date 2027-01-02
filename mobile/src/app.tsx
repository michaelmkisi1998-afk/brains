import { usePreventScreenCapture } from 'expo-screen-capture';
import { useCallback, useEffect, useMemo, useState } from 'react';
import { AppState, BackHandler, StatusBar, useColorScheme } from 'react-native';
import { SafeAreaProvider } from 'react-native-safe-area-context';
import { type Outcome, Sync } from './keep/sync';
import { Stopped, type StopReason, Vault } from './keep/vault';
import { once } from './once';
import { android } from './phone/android';
import { Attention } from './screens/attention';
import { type Base, BaseContext, type Place } from './screens/base';
import { FormScreen } from './screens/form';
import { Home } from './screens/home';
import { Join } from './screens/join';
import { Body, Button, Notice, Page, Title } from './screens/parts';
import { words } from './words';

const BRIEFED = 'briefed';
/** While files are being checked at base. */
const ASK_AGAIN = 30_000;

/** Opens the phone once for the whole program, however often the screen is made. */
function ready() {
  once.ready ??= Vault.open(android)
    .then((vault) => ({ vault, sync: new Sync(android, vault, () => once.changed()) }))
    .catch((error) => {
      once.ready = undefined; // Then the next screen may try again.
      throw error;
    });
  return once.ready;
}

export function App() {
  // Nothing of a person's answers is in a screenshot or in the list of recent apps.
  usePreventScreenCapture();
  const [opened, setOpened] = useState<Awaited<ReturnType<typeof ready>>>();
  const [stop, setStop] = useState<StopReason>();
  useEffect(() => {
    ready().then(setOpened, (error) =>
      setStop(error instanceof Stopped ? error.reason : 'cannot_open'),
    );
  }, []);
  return (
    <SafeAreaProvider>
      {opened ? (
        <Open vault={opened.vault} syncer={opened.sync} />
      ) : (
        <Page>
          {stop ? <Notice {...words.stops[stop]} tone="bad" /> : <Title words={words.opening} />}
        </Page>
      )}
    </SafeAreaProvider>
  );
}

function Open({ vault, syncer }: { vault: Vault; syncer: Sync }) {
  const { store } = vault;
  const [place, go] = useState<Place>({ name: 'home' });
  const [turn, setTurn] = useState(0);
  const [known, setKnown] = useState<{ briefed: boolean; seats: number }>();
  const [syncing, setSyncing] = useState(false);
  const [outcome, setOutcome] = useState<Outcome | 'failed' | null>(null);
  const changed = useCallback(() => setTurn((n) => n + 1), []);
  useEffect(() => {
    once.changed = changed;
  }, [changed]);
  const sync = useCallback(() => {
    setSyncing(true);
    syncer
      .run()
      .then(setOutcome, () => setOutcome('failed'))
      .finally(() => {
        setSyncing(false);
        changed();
      });
  }, [syncer, changed]);

  // biome-ignore lint/correctness/useExhaustiveDependencies: a new turn means that something changed.
  useEffect(() => {
    Promise.all([store.note(BRIEFED), store.seats()]).then(
      ([briefed, seats]) => setKnown({ briefed: !!briefed, seats: seats.length }),
      () => setOutcome('failed'),
    );
  }, [store, turn]);

  const joined = !!known?.seats;
  useEffect(() => {
    if (!joined) return;
    sync();
    const heard = AppState.addEventListener('change', (state) => {
      if (state === 'active') sync();
    });
    return () => heard.remove();
  }, [joined, sync]);
  const checking = outcome !== null && outcome !== 'failed' && outcome.checking;
  useEffect(() => {
    if (!checking || syncing) return;
    const timer = setTimeout(() => AppState.currentState === 'active' && sync(), ASK_AGAIN);
    return () => clearTimeout(timer);
  }, [checking, syncing, sync]);

  // The form has its own way back.
  useEffect(() => {
    if (place.name === 'home' || place.name === 'form') return;
    const heard = BackHandler.addEventListener('hardwareBackPress', () => {
      go({ name: 'home' });
      return true;
    });
    return () => heard.remove();
  }, [place]);

  const base: Base = useMemo(
    () => ({ phone: android, vault, turn, changed, go, sync, syncing, outcome }),
    [vault, turn, changed, sync, syncing, outcome],
  );
  const dark = useColorScheme() === 'dark' && place.name !== 'form';
  return (
    <BaseContext value={base}>
      <StatusBar barStyle={dark ? 'light-content' : 'dark-content'} />
      {!known ? (
        <Page>
          <Title words={words.opening} />
        </Page>
      ) : !known.briefed ? (
        <Brief done={() => store.setNote(BRIEFED, '1').then(changed, () => setOutcome('failed'))} />
      ) : !known.seats || place.name === 'join' ? (
        <Join first={!known.seats} />
      ) : place.name === 'form' ? (
        <FormScreen key={place.draft} id={place.draft} />
      ) : place.name === 'attention' ? (
        <Attention />
      ) : (
        <Home />
      )}
    </BaseContext>
  );
}

/** Before anyone starts: what is lost with the phone. */
function Brief({ done }: { done: () => void }) {
  const { title, plain, body, go } = words.brief;
  return (
    <Page bottom={<Button main words={go} onPress={done} />}>
      <Title words={[title, plain]} />
      {body.map((line) => (
        <Body key={line}>{line}</Body>
      ))}
    </Page>
  );
}
