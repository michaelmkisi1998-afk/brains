import type { ReactNode } from 'react';
import {
  Alert,
  KeyboardAvoidingView,
  Pressable,
  ScrollView,
  StyleSheet,
  Text,
  View,
} from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import { LABEL, type Look, TOUCH, useLook } from '../look';
import type { Pair } from '../words';

/** A page of the base. What matters most stands at the bottom, where a thumb reaches it. */
export function Page({ children, bottom }: { children: ReactNode; bottom?: ReactNode }) {
  const look = useLook();
  const edge = useSafeAreaInsets();
  return (
    <KeyboardAvoidingView
      behavior="padding"
      style={[parts.fill, { backgroundColor: look.ground, paddingTop: edge.top }]}
    >
      <ScrollView contentContainerStyle={parts.page} keyboardShouldPersistTaps="handled">
        {children}
      </ScrollView>
      <View style={[parts.bottom, { paddingBottom: edge.bottom + 12, borderColor: look.line }]}>
        {bottom}
      </View>
    </KeyboardAvoidingView>
  );
}

export function Title({ words: [word, plain] }: { words: Pair }) {
  const look = useLook();
  return (
    <View accessible accessibilityRole="header" accessibilityLabel={`${word}, ${plain}`}>
      <Text style={[parts.title, { color: look.text }]}>{word}</Text>
      <Text style={[parts.small, { color: look.soft }]}>{plain}</Text>
    </View>
  );
}

export function Heading({ children }: { children: string }) {
  return (
    <Text accessibilityRole="header" style={[parts.heading, { color: useLook().text }]}>
      {children}
    </Text>
  );
}

export function Body({ children, tone = 'text' }: { children: ReactNode; tone?: keyof Look }) {
  return <Text style={[parts.body, { color: useLook()[tone] }]}>{children}</Text>;
}

/** The military word, and its plain meaning under it. Both are spoken. */
export function Button({
  words: [word, plain],
  onPress,
  main = false,
  disabled = false,
  about,
}: {
  words: Pair;
  onPress: () => void;
  main?: boolean;
  disabled?: boolean;
  /** Spoken in place of the words, where several buttons say the same. */
  about?: string;
}) {
  const look = useLook();
  const colour = main && !disabled ? look.onMain : look.text;
  return (
    <Pressable
      accessibilityRole="button"
      accessibilityLabel={about ? `${word}, ${about}` : `${word}, ${plain}`}
      accessibilityState={{ disabled }}
      disabled={disabled}
      onPress={onPress}
      style={({ pressed }) => [
        parts.button,
        { borderColor: main && !disabled ? look.main : look.line, opacity: pressed ? 0.7 : 1 },
        main && !disabled && { backgroundColor: look.main },
      ]}
    >
      <Text style={[parts.label, { color: colour }]}>{word}</Text>
      <Text style={[parts.small, { color: colour }]}>{plain}</Text>
    </Pressable>
  );
}

export function Notice({
  title,
  body,
  tone = 'line',
  children,
}: {
  title: string;
  body: string;
  tone?: keyof Look;
  children?: ReactNode;
}) {
  const look = useLook();
  return (
    <View
      accessibilityLiveRegion="polite"
      style={[parts.card, { backgroundColor: look.panel, borderColor: look[tone] }]}
    >
      <Heading>{title}</Heading>
      <Body>{body}</Body>
      {children}
    </View>
  );
}

export function Card({ children }: { children: ReactNode }) {
  const look = useLook();
  return (
    <View style={[parts.card, { backgroundColor: look.panel, borderColor: look.panel }]}>
      {children}
    </View>
  );
}

/** Nothing is deleted without this. The way back comes first. */
export const askFirst = (
  { title, body }: { title: string; body: string },
  keep: string,
  [word, plain]: Pair,
  go: () => void,
) =>
  Alert.alert(title, body, [
    { text: keep, style: 'cancel' },
    { text: `${word} (${plain})`, style: 'destructive', onPress: go },
  ]);

export const parts = StyleSheet.create({
  fill: { flex: 1 },
  page: { padding: 16, gap: 16 },
  bottom: { paddingHorizontal: 16, paddingTop: 12, gap: 8, borderTopWidth: 1 },
  title: { fontFamily: LABEL, fontWeight: '700', fontSize: 30, textTransform: 'uppercase' },
  heading: { fontFamily: LABEL, fontWeight: '700', fontSize: 20 },
  label: { fontFamily: LABEL, fontWeight: '700', fontSize: 20, textTransform: 'uppercase' },
  body: { fontSize: 17, lineHeight: 25 },
  small: { fontSize: 15, lineHeight: 22 },
  button: {
    ...{ minHeight: TOUCH, paddingVertical: 8, paddingHorizontal: 16, borderWidth: 1 },
    ...{ borderRadius: 2, alignItems: 'center', justifyContent: 'center' },
  },
  card: { padding: 16, gap: 8, borderWidth: 1, borderRadius: 2 },
});
