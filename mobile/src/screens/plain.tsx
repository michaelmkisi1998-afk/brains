import type { ReactNode } from 'react';
import { Pressable, StyleSheet, Text } from 'react-native';
import { PLAIN, TOUCH } from '../look';

/** A button that a respondent may see. No theme, no movement. */
export function PlainButton({
  children,
  onPress,
  main = false,
  disabled = false,
  grow = false,
}: {
  children: string;
  onPress: () => void;
  main?: boolean;
  disabled?: boolean;
  grow?: boolean;
}) {
  return (
    <Pressable
      accessibilityRole="button"
      accessibilityState={{ disabled }}
      disabled={disabled}
      onPress={onPress}
      style={[plain.button, grow && plain.grow, main && plain.main, disabled && { opacity: 0.5 }]}
    >
      <Text style={[plain.text, plain.middle, main && { color: PLAIN.ground }]}>{children}</Text>
    </Pressable>
  );
}

export function Say({
  children,
  soft = false,
  strong = false,
}: {
  children: ReactNode;
  soft?: boolean;
  strong?: boolean;
}) {
  return (
    <Text style={[plain.text, soft && { color: PLAIN.soft }, strong && plain.strong]}>
      {children}
    </Text>
  );
}

export const plain = StyleSheet.create({
  fill: { flex: 1, backgroundColor: PLAIN.ground },
  grow: { flexGrow: 1, flexBasis: 120 },
  text: { fontSize: 18, lineHeight: 27, color: PLAIN.text },
  strong: { fontWeight: '600' },
  middle: { textAlign: 'center' },
  wrong: { fontSize: 18, lineHeight: 27, fontWeight: '600', color: PLAIN.bad },
  button: {
    ...{ minHeight: TOUCH, paddingVertical: 10, paddingHorizontal: 16, justifyContent: 'center' },
    ...{ borderWidth: 1, borderRadius: 8, borderColor: PLAIN.soft, backgroundColor: PLAIN.ground },
    maxWidth: '100%', // With the largest text, long words go to a second line, not off the screen.
  },
  main: { backgroundColor: PLAIN.main, borderColor: PLAIN.main },
  field: {
    ...{ minHeight: TOUCH, paddingVertical: 10, paddingHorizontal: 12, borderWidth: 1 },
    ...{ borderRadius: 8, borderColor: PLAIN.soft, fontSize: 18, color: PLAIN.text },
  },
  choice: {
    ...{ minHeight: TOUCH, padding: 12, borderWidth: 1, borderRadius: 8, borderColor: PLAIN.soft },
    ...{ flexDirection: 'row', alignItems: 'center', gap: 12 },
  },
  chosen: { borderColor: PLAIN.main, backgroundColor: PLAIN.chosen },
  mark: { width: 22, height: 22, borderWidth: 2, borderColor: PLAIN.soft },
  marked: { borderColor: PLAIN.main, backgroundColor: PLAIN.main },
  row: { flexDirection: 'row', flexWrap: 'wrap', gap: 12 },
});
