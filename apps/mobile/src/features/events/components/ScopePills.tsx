import { Pressable, StyleSheet, Text, View } from "react-native";

import { createStyles } from "@/theme";

export type EventScope = "week" | "today" | "now";

const SCOPES: { value: EventScope; label: string; accessibilityLabel?: string }[] = [
  { value: "week", label: "Hafta" },
  { value: "today", label: "Bugün" },
  { value: "now", label: "Şu an", accessibilityLabel: "Şu an gerçekleşenler" },
];

/** Hafta · Bugün · Şu an (#371): web'deki hap seçicilerin eşi; takvim ve harita aynı seçimi kullanır. */
export function ScopePills({
  value,
  onChange,
}: {
  value: EventScope;
  onChange: (scope: EventScope) => void;
}) {
  const styles = useStyles();
  return (
    <View style={styles.row} accessibilityRole="radiogroup" accessibilityLabel="Etkinlik zamanı">
      {SCOPES.map((scope) => {
        const selected = scope.value === value;
        return (
          <Pressable
            key={scope.value}
            accessibilityRole="radio"
            accessibilityLabel={scope.accessibilityLabel ?? scope.label}
            accessibilityState={{ checked: selected }}
            hitSlop={6}
            onPress={() => onChange(scope.value)}
            style={[styles.pill, selected && styles.pillSelected]}
          >
            <Text style={[styles.text, selected && styles.textSelected]}>{scope.label}</Text>
          </Pressable>
        );
      })}
    </View>
  );
}

const useStyles = createStyles((theme) =>
  StyleSheet.create({
    row: { flexDirection: "row", gap: theme.spacing[2] },
    pill: {
      minHeight: 32,
      justifyContent: "center",
      paddingHorizontal: theme.spacing[4],
      borderRadius: 999,
      borderWidth: 1,
      borderColor: theme.colors.border,
    },
    pillSelected: {
      backgroundColor: theme.colors.surface,
      borderColor: theme.colors.textSecondary,
    },
    text: { color: theme.colors.textSecondary, fontSize: theme.fontSize.sm },
    textSelected: { color: theme.colors.textPrimary, fontWeight: theme.fontWeight.bold },
  }),
);
