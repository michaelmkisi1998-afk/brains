import { type ComponentRef, useEffect, useRef, useState } from 'react';
import { AccessibilityInfo, Pressable, Text, TextInput, View } from 'react-native';
import type { Json } from '../../../web/lib/form-rules';
import { numberFrom } from '../../../web/lib/numbers';
import { limitsOf, mayBeLeft, type Step, scaleOf, wordsFor } from '../../../web/lib/respond';
import type { RespondentWords } from '../../../web/words/respondent';
import type { PhoneWords } from '../words';
import { PlainButton, plain, Say } from './plain';

export type Kind = 'location' | 'image' | 'audio' | 'file';
type Asked = {
  step: Step;
  w: RespondentWords;
  p: PhoneWords;
  language: string;
  value: Json | undefined;
  put: (value: Json | undefined) => void;
  capture: (kind: Kind) => void;
};

/** One question, as web/components/respondent-question.tsx shows it in a browser. */
export function Question({ faults, ...asked }: Asked & { faults: string[] }) {
  const { step, w, language, value, put } = asked;
  const { question, group, row } = step;
  const title = useRef<ComponentRef<typeof Text>>(null);
  // Somebody who listens to the screen hears the new question first.
  useEffect(() => {
    if (title.current) AccessibilityInfo.sendAccessibilityEvent(title.current, 'focus');
  }, []);
  const label = question.label[language] || question.key;
  const notes = [
    question.hint?.[language],
    limitsOf(question, w, language),
    question.type === 'multiple_select' && w.many,
    mayBeLeft(question) && w.optional,
  ].filter((note) => !!note);
  return (
    <View style={{ gap: 12 }}>
      {group && row !== undefined && (
        <Say soft>{w.which(group.label[language] || group.key, row + 1)}</Say>
      )}
      <Text ref={title} accessible style={[plain.text, plain.strong]}>
        {label}
      </Text>
      {notes.map((note) => (
        <Say key={String(note)} soft>
          {note}
        </Say>
      ))}
      <Answer {...asked} label={label} />
      {value !== undefined && !question.required && question.type !== 'repeat_group' && (
        <PlainButton onPress={() => put(undefined)}>{w.clear}</PlainButton>
      )}
      {faults[0] !== undefined && (
        <Text accessibilityLiveRegion="assertive" accessibilityRole="alert" style={plain.wrong}>
          {wordsFor(question, faults[0], w)}
        </Text>
      )}
    </View>
  );
}

function Answer({ label, ...asked }: Asked & { label: string }) {
  const { step, w, p, language, value, put, capture } = asked;
  const { question } = step;
  const { type, options = [] } = question;
  if (type === 'multiple_select') {
    const chosen = Array.isArray(value) ? value : [];
    return options.map((one) => {
      const on = chosen.includes(one.value);
      const next = on ? chosen.filter((v) => v !== one.value) : [...chosen, one.value];
      return (
        <Choice
          key={one.value}
          many
          on={on}
          label={one.label[language] || one.value}
          choose={() => put(next.length ? next : undefined)}
        />
      );
    });
  }
  const choices: [Json, string][] =
    type === 'single_select'
      ? options.map((one) => [one.value, one.label[language] || one.value])
      : type === 'yes_no'
        ? [
            [true, w.yes],
            [false, w.no],
          ]
        : type === 'consent'
          ? [
              [true, w.agree],
              [false, w.disagree],
            ]
          : scaleOf(question).map((n) => [n, String(n)]);
  if (choices.length || type === 'single_select')
    return choices.map(([one, says]) => (
      <Choice key={String(one)} on={value === one} label={says} choose={() => put(one)} />
    ));
  if (type === 'repeat_group') {
    const rows = Array.isArray(value) ? value : [];
    return (
      <>
        <Text accessibilityLiveRegion="polite" style={plain.text}>
          {w.rows(rows.length)}
        </Text>
        {rows.map((_, n) => (
          // biome-ignore lint/suspicious/noArrayIndexKey: a row has no other name than its number.
          <PlainButton key={n} onPress={() => put(rows.filter((_, m) => m !== n))}>
            {w.remove(n + 1)}
          </PlainButton>
        ))}
        <PlainButton onPress={() => put([...rows, {}])}>{w.add}</PlainButton>
      </>
    );
  }
  if (type === 'location' || type === 'image' || type === 'audio' || type === 'file')
    return (
      <>
        {value !== undefined && (
          <Text accessibilityLiveRegion="polite" style={plain.text}>
            {type === 'file' ? p.original : w.captured}
          </Text>
        )}
        <PlainButton onPress={() => capture(type)}>{w.capture[type]}</PlainButton>
      </>
    );
  if (type === 'integer' || type === 'decimal' || type === 'rating')
    return <NumberTyped label={label} value={value} put={put} />;
  const text = typeof value === 'string' ? value : '';
  if (type === 'date')
    return (
      <Parts
        value={text}
        between="-"
        // Written as day, month, year, and kept as year, month, day.
        fields={[
          { label: p.day, digits: 2, place: 2 },
          { label: p.month, digits: 2, place: 1 },
          { label: p.year, digits: 4, place: 0 },
        ]}
        put={put}
      />
    );
  if (type === 'time')
    return (
      <Parts
        value={text}
        between=":"
        fields={[
          { label: p.hour, digits: 2, place: 0 },
          { label: p.minute, digits: 2, place: 1 },
        ]}
        put={put}
      />
    );
  const long = type === 'long_text';
  return (
    <TextInput
      accessibilityLabel={label}
      {...QUIET}
      multiline={long}
      numberOfLines={long ? 4 : 1}
      textAlignVertical={long ? 'top' : 'center'}
      value={text}
      onChangeText={(typed) => put(typed || undefined)}
      style={[plain.field, long && { minHeight: 120 }]}
    />
  );
}

function Choice({
  on,
  many = false,
  label,
  choose,
}: {
  on: boolean;
  many?: boolean;
  label: string;
  choose: () => void;
}) {
  return (
    <Pressable
      accessibilityRole={many ? 'checkbox' : 'radio'}
      accessibilityState={{ checked: on }}
      accessibilityLabel={label}
      onPress={choose}
      style={[plain.choice, on && plain.chosen]}
    >
      <View style={[plain.mark, { borderRadius: many ? 4 : 11 }, on && plain.marked]} />
      <Text style={[plain.text, { flex: 1 }]}>{label}</Text>
    </Pressable>
  );
}

/** Keeps what was typed. "2,5" is a number too, and "about 5" stays as it is until it is put right. */
function NumberTyped({ label, value, put }: Pick<Asked, 'value' | 'put'> & { label: string }) {
  const [typed, setTyped] = useState(value === undefined ? '' : String(value));
  useEffect(() => {
    if (value === undefined) setTyped('');
  }, [value]);
  return (
    <TextInput
      accessibilityLabel={label}
      {...QUIET}
      keyboardType="numeric"
      value={typed}
      onChangeText={(text) => {
        setTyped(text);
        const n = numberFrom(text);
        put(text.trim() ? (Number.isFinite(n) ? n : text) : undefined);
      }}
      style={plain.field}
    />
  );
}

/** The keyboard must not keep or learn what somebody answers. */
const QUIET = {
  autoComplete: 'off',
  importantForAutofill: 'no',
  autoCorrect: false,
  spellCheck: false,
} as const;

type Part = { label: string; digits: number; place: number };
/** A date or a time in a few small fields. A birthday long ago is slow to find in a calendar. */
function Parts({
  value,
  between,
  fields,
  put,
}: {
  value: string;
  between: string;
  fields: Part[];
  put: Asked['put'];
}) {
  const [typed, setTyped] = useState(() => value.split(between));
  useEffect(() => {
    if (!value) setTyped([]);
  }, [value]);
  const change = (place: number, text: string) => {
    const next = Array.from({ length: fields.length }, (_, n) => (n === place ? text : typed[n]));
    setTyped(next.map((one) => one ?? ''));
    const digits = (n: number) => fields.find((one) => one.place === n)?.digits ?? 2;
    // A year is never filled up: "85" could be 1985 or 85.
    const full = next.map((one, n) => (one && digits(n) === 2 ? one.padStart(2, '0') : one));
    put(next.some(Boolean) ? full.map((one) => one ?? '').join(between) : undefined);
  };
  return (
    <View style={plain.row}>
      {fields.map(({ label, digits, place }) => (
        <View key={label} style={[plain.grow, { flexBasis: 80 }]}>
          <Say>{label}</Say>
          <TextInput
            accessibilityLabel={label}
            {...QUIET}
            keyboardType="number-pad"
            maxLength={digits}
            value={typed[place] ?? ''}
            onChangeText={(text) => change(place, text)}
            style={plain.field}
          />
        </View>
      ))}
    </View>
  );
}
