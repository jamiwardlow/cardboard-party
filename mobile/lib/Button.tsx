import { Pressable, Text } from 'react-native';
import { colors, fonts } from './theme';

// DESIGN.md "Native mapping" buttons: hero yellow, otherwise keyline violet; matcha when pressed; danger = bg2 + danger text.
export function Button({ title, onPress, danger, hero, disabled }:
  { title: string; onPress: () => void; danger?: boolean; hero?: boolean; disabled?: boolean }) {
  return (
    <Pressable onPress={onPress} disabled={disabled} accessibilityRole="button" accessibilityState={{ disabled }}
      style={({ pressed }) => ({ borderWidth: 2, borderColor: colors.ink, paddingHorizontal: 16, paddingVertical: 8,
        opacity: disabled ? 0.5 : 1,
        backgroundColor: danger ? (pressed ? colors.bg3 : colors.bg2) : pressed ? colors.matcha : hero ? colors.yellow : colors.keylineRing })}>
      <Text style={{ fontFamily: fonts.label, textTransform: 'uppercase', letterSpacing: 0.5,
        color: danger ? colors.danger : colors.onFill }}>{title}</Text>
    </Pressable>
  );
}
