import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { BackHandler, KeyboardAvoidingView, ScrollView, Text, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import {
  answer,
  answerTo,
  dateHere,
  END,
  faultsOf,
  lookAtForm,
  type Step,
  stepsOf,
} from '../../../web/lib/respond';
import { respondentWords } from '../../../web/words/respondent';
import { CannotClean } from '../keep/clean';
import {
  type Definition,
  type Filled,
  firstFault,
  type Json,
  type Limits,
  tooMuch,
} from '../keep/record';
import { Saver } from '../keep/saver';
import { type Draft, FileMissing } from '../keep/store';
import { FileTooLarge } from '../keep/vault';
import { PLAIN } from '../look';
import { takePlain } from '../phone/android';
import { LANGUAGES, phoneWords } from '../words';
import { useBase } from './base';
import { CaptureFailed, type Problem, pickFile, TakePhoto, TakeSound, takePlace } from './capture';
import { PlainButton, plain, Say } from './plain';
import { type Kind, Question } from './question';

type Loaded = { draft: Draft; form: Definition; title: string; limits: Limits };

export function FormScreen({ id }: { id: string }) {
  const { vault, go } = useBase();
  const [loaded, setLoaded] = useState<Loaded>();
  useEffect(() => {
    const load = async () => {
      const { store } = vault;
      const draft = await store.draft(id);
      const seat = (await store.seats()).find((one) => one.id === draft?.seat);
      if (!draft || !seat) return go({ name: 'home' });
      const form = await store.definition(draft.seat, draft.form);
      const line = (await store.forms()).find(
        (one) => one.id === draft.form && one.seat === seat.id,
      );
      setLoaded({ draft, form, title: line?.title ?? '', limits: seat.limits });
    };
    load().catch(() => go({ name: 'home' }));
  }, [vault, id, go]);
  return loaded ? <Interview {...loaded} /> : <View style={plain.fill} />;
}

/** The form as the person who answers sees it: plain, light and silent, one question at a time. */
function Interview({ draft, form, title, limits }: Loaded) {
  const { phone, vault, go, changed } = useBase();
  const { store } = vault;
  const [filled, setFilled] = useState<Filled>(draft.filled);
  const [language, setLanguage] = useState(draft.language);
  const [tried, setTried] = useState('');
  const [taking, setTaking] = useState<{ kind: 'image' | 'audio'; step: Step }>();
  const [busy, setBusy] = useState(false);
  /** The same, known at once and not only after the screen was drawn again. */
  const working = useRef(false);
  const hold = (on: boolean) => {
    working.current = on;
    setBusy(on);
  };
  const [saved, setSaved] = useState(true);
  const [note, setNote] = useState('');
  const spoken = useRef(language);
  const saver = useMemo(
    () =>
      new Saver(async (next, file) => {
        await vault.remove(await store.saveDraft(draft.id, next, spoken.current, file));
      }, setSaved),
    [vault, store, draft.id],
  );
  const w = respondentWords(language);
  const p = phoneWords(language);
  const edge = useSafeAreaInsets();

  const seen = lookAtForm(form, filled, dateHere(phone.now()));
  const steps = stepsOf(form, seen);
  const ended = filled.at === END;
  const at = ended
    ? steps.length
    : Math.max(
        0,
        steps.findIndex((one) => one.path === filled.at),
      );
  const step = steps[at];
  const wrong = step ? faultsOf(seen, step) : [];
  const asks = !!form.requires_consent && filled.consent !== true;
  const refused = asks && filled.consent === false;

  const fill = (next: Filled) => {
    setFilled(next);
    saver.put(next);
  };
  const turn = (next: Filled) => {
    setTried('');
    setNote('');
    fill(next);
  };
  /** The server would keep a record that is too full only as a text. So it is stopped before. */
  const tooFull = (next: Filled) => {
    const what = tooMuch(form, lookAtForm(form, next, dateHere(phone.now())), limits);
    const grows = JSON.stringify(next.answers).length > JSON.stringify(filled.answers).length;
    if (!what || !grows) return false;
    setNote(p.full[what]);
    return true;
  };
  const put = (next: Filled) => {
    if (tooFull(next)) return;
    setNote('');
    fill(next);
  };
  const leave = useCallback(async () => {
    await saver.idle();
    changed();
    go({ name: 'home' });
  }, [saver, changed, go]);
  /** Whatever the camera or the recorder has written by then is deleted too. */
  const stopTaking = useCallback(() => {
    setTaking(undefined);
    phone.disk.clearPlain().catch(() => undefined);
  }, [phone]);
  const back = useCallback(() => {
    if (busy) return;
    if (taking) stopTaking();
    else if (asks || !at) leave();
    else {
      setTried('');
      setNote('');
      const next = { ...filled, at: steps[at - 1]?.path };
      setFilled(next);
      saver.put(next);
    }
  }, [busy, taking, stopTaking, asks, at, leave, filled, steps, saver]);
  useEffect(() => {
    const heard = BackHandler.addEventListener('hardwareBackPress', () => {
      back();
      return true;
    });
    return () => heard.remove();
  }, [back]);

  const onward = () => {
    if (!step) return;
    if (wrong.length) return setTried(step.path);
    turn({ ...filled, at: steps[at + 1]?.path ?? END });
  };
  /** From the person. While a photo or a place is on its way, it would undo what is being saved. */
  const say = (value: Json | undefined) => {
    if (step && !working.current) put({ ...answer(filled, step, value), at: step.path });
  };
  const finish = async () => {
    if (working.current) return;
    const now = phone.now();
    const fault = refused ? undefined : firstFault(form, filled, now);
    if (fault) {
      setTried(fault.path);
      return fill({ ...filled, at: fault.path });
    }
    hold(true);
    try {
      await saver.idle();
      const { version, ciphers } = phone;
      await vault.remove(await store.finish(draft.id, filled, now, version, ciphers));
      changed();
      go({ name: 'home' });
    } catch (error) {
      hold(false);
      const lost =
        error instanceof FileMissing &&
        steps.find(
          (one) => one.question.key === error.question && answerTo(filled, one) === error.sha256,
        );
      if (!lost) return setSaved(false);
      turn({ ...filled, at: lost.path });
      setNote(p.lost);
    }
  };

  const failed = useCallback(
    (problem: Problem) => {
      stopTaking();
      setNote(p.problems[problem]);
    },
    [p, stopTaking],
  );
  /** Seals the bytes and saves them with the answer that names them, in one step. */
  const keep = async (to: Step, bytes: Uint8Array) => {
    const file = await vault.seal(to.question.key, bytes, limits.media_bytes);
    const next = { ...answer(filled, to, file.sha256), at: to.path };
    if (tooFull(next)) return vault.remove([file.name]);
    await saver.withFile(next, file);
    setFilled(next);
  };
  const work = async (doing: () => Promise<void>) => {
    if (working.current) return;
    hold(true);
    setTaking(undefined);
    setNote('');
    try {
      await doing();
    } catch (error) {
      failed(
        error instanceof CaptureFailed
          ? error.problem
          : error instanceof CannotClean
            ? 'clean'
            : error instanceof FileTooLarge
              ? 'large'
              : 'other',
      );
    }
    hold(false);
  };
  const capture = (kind: Kind) => {
    if (!step || working.current) return;
    if (kind === 'image' || kind === 'audio') return setTaking({ kind, step });
    return work(async () => {
      if (kind === 'location') {
        const place = await takePlace();
        return put({ ...answer(filled, step, place), at: step.path });
      }
      const bytes = await pickFile();
      if (bytes) await keep(step, bytes);
    });
  };

  if (taking) {
    const Taking = taking.kind === 'image' ? TakePhoto : TakeSound;
    return (
      <Taking
        p={p}
        done={(uri) => work(() => takePlain(uri, (bytes) => keep(taking.step, bytes)))}
        fail={failed}
        cancel={stopTaking}
      />
    );
  }

  const progress = w.progress(at + 1, steps.length);
  const languages = form.languages.filter((one) => one !== language);
  return (
    <KeyboardAvoidingView behavior="padding" style={[plain.fill, { paddingTop: edge.top }]}>
      <ScrollView
        // A new question starts at its top.
        key={asks ? 'consent' : (step?.path ?? END)}
        contentContainerStyle={{ padding: 16, gap: 16 }}
        keyboardShouldPersistTaps="handled"
      >
        {/* Up here, so that nobody takes them for answers. */}
        <View style={plain.row}>
          {languages.map((one) => (
            <PlainButton
              key={one}
              disabled={busy}
              onPress={() => {
                spoken.current = one;
                setLanguage(one);
                setNote('');
                saver.put(filled);
              }}
            >
              {LANGUAGES[one] ?? one}
            </PlainButton>
          ))}
          <PlainButton disabled={busy} onPress={leave}>
            {p.leave}
          </PlainButton>
        </View>
        <Say strong>{title}</Say>
        {!saved && (
          <Text accessibilityRole="alert" accessibilityLiveRegion="assertive" style={plain.wrong}>
            {p.notSaved}
          </Text>
        )}
        {refused ? (
          <>
            <Say strong>{w.refused}</Say>
            <Say>{w.refusedBody}</Say>
          </>
        ) : asks ? (
          <>
            <Say strong>{w.consent}</Say>
            <Say>{form.consent_text?.[language] ?? ''}</Say>
            {/* The same size, colour and order of weight: neither answer is the better one. */}
            <PlainButton
              onPress={() => turn({ ...filled, consent: true, answers: {}, at: undefined })}
            >
              {w.agree}
            </PlainButton>
            <PlainButton
              onPress={() => turn({ ...filled, consent: false, answers: {}, at: undefined })}
            >
              {w.disagree}
            </PlainButton>
          </>
        ) : !steps.length ? (
          <Say>{w.empty}</Say>
        ) : step ? (
          <>
            <Say soft>{progress}</Say>
            <View
              accessibilityElementsHidden
              importantForAccessibility="no-hide-descendants"
              style={{ height: 6, backgroundColor: PLAIN.track }}
            >
              <View
                style={{
                  ...{ height: 6, backgroundColor: PLAIN.main },
                  width: `${Math.round(((at + 1) / steps.length) * 100)}%`,
                }}
              />
            </View>
            <Question
              key={step.path}
              {...{ step, w, p, language, capture }}
              value={answerTo(filled, step)}
              put={say}
              faults={tried === step.path ? wrong : []}
            />
          </>
        ) : (
          <>
            <Say strong>{w.end}</Say>
            <Say>{w.endBody}</Say>
          </>
        )}
        {!!note && (
          <Text accessibilityRole="alert" accessibilityLiveRegion="assertive" style={plain.wrong}>
            {note}
          </Text>
        )}
        {busy && <Say soft>{p.working}</Say>}
      </ScrollView>
      <View style={[plain.row, { padding: 16, paddingBottom: edge.bottom + 12 }]}>
        {!asks && at > 0 && (
          <PlainButton grow disabled={busy} onPress={back}>
            {w.back}
          </PlainButton>
        )}
        {!asks && step ? (
          <PlainButton main grow disabled={busy} onPress={onward}>
            {w.next}
          </PlainButton>
        ) : (
          (refused || (!asks && ended)) && (
            <PlainButton main grow disabled={busy} onPress={finish}>
              {p.finish}
            </PlainButton>
          )
        )}
      </View>
    </KeyboardAvoidingView>
  );
}
