import { useEffect, useState } from 'react';
import { StyleSheet, TextInput } from 'react-native';
import { Offline, Refusal } from '../keep/call';
import { join, unfinished } from '../keep/join';
import { useLook } from '../look';
import { words } from '../words';
import { useBase } from './base';
import { Body, Button, Notice, Page, parts, Title } from './parts';

const w = words.join;

export function Join({ first }: { first: boolean }) {
  const { phone, vault, go, sync, changed } = useBase();
  const look = useLook();
  const [code, setCode] = useState('');
  const [before, setBefore] = useState(false);
  const [busy, setBusy] = useState(false);
  const [wrong, setWrong] = useState<{ title: string; body: string }>();
  useEffect(() => {
    unfinished(phone).then(
      (found) => {
        if (!found) return;
        setCode(found);
        setBefore(true);
      },
      () => undefined,
    );
  }, [phone]);

  const send = async () => {
    if (!code.trim()) return setWrong({ title: w.empty, body: w.help });
    setBusy(true);
    setWrong(undefined);
    try {
      await join(phone, vault.store, code);
      changed();
      go({ name: 'home' });
      sync();
    } catch (error) {
      setWrong(troubleOf(error));
      setBusy(false);
    }
  };

  return (
    <Page
      bottom={
        <>
          <Button main words={busy ? w.busy : w.go} disabled={busy} onPress={send} />
          {!first && (
            <Button words={[w.back, words.base[1]]} onPress={() => go({ name: 'home' })} />
          )}
        </>
      }
    >
      <Title words={w.title} />
      <Body>{w.help}</Body>
      {before && <Body tone="soft">{w.unfinished}</Body>}
      <Body>{w.code}</Body>
      <TextInput
        accessibilityLabel={w.code}
        accessibilityHint={w.example}
        value={code}
        onChangeText={setCode}
        autoCapitalize="characters"
        autoCorrect={false}
        autoComplete="off"
        placeholder={w.example}
        placeholderTextColor={look.soft}
        onSubmitEditing={send}
        style={[parts.body, style.field, { color: look.text, borderColor: look.line }]}
      />
      {wrong && <Notice {...wrong} tone="bad" />}
    </Page>
  );
}

/** What went wrong, in words for the operator. */
export function troubleOf(error: unknown): { title: string; body: string } {
  if (error instanceof Offline) return words.sync.offline;
  if (!(error instanceof Refusal)) return words.failed;
  const { type, title, detail, action } = error.trouble;
  return (
    words.trouble[type] ??
    (title
      ? { title, body: [detail, action].filter(Boolean).join(' ') }
      : (words.trouble.unknown as { title: string; body: string }))
  );
}

const style = StyleSheet.create({
  field: { minHeight: 52, borderWidth: 1, borderRadius: 2, paddingHorizontal: 12, fontSize: 22 },
});
