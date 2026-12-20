import MaterialCommunityIcons from "@expo/vector-icons/MaterialCommunityIcons";
import { Pressable, StyleSheet, Text, View } from "react-native";

import { createStyles, useTheme } from "@/theme";

import { formatWeekLabel } from "../schedule";

/**
 * Hafta gezinmesi (#371): okların arasında küçük tarih aralığı; başka haftadayken "Bu hafta".
 * Web'deki takvim başlığının eşi.
 */
export function WeekNav({
  weekStart,
  isCurrentWeek,
  onPrevious,
  onNext,
  onToday,
}: {
  weekStart: Date;
  isCurrentWeek: boolean;
  onPrevious: () => void;
  onNext: () => void;
  onToday: () => void;
}) {
  const styles = useStyles();
  const theme = useTheme();
  const arrow = (name: "chevron-left" | "chevron-right", label: string, onPress: () => void) => (
    <Pressable
      accessibilityRole="button"
      accessibilityLabel={label}
      onPress={onPress}
      style={({ pressed }) => [styles.arrow, pressed && styles.pressed]}
    >
      <MaterialCommunityIcons
        name={name}
        size={24}
        style={{ color: theme.colors.textPrimary }}
        accessibilityElementsHidden
        importantForAccessibility="no"
      />
    </Pressable>
  );
  return (
    <View style={styles.row}>
      {arrow("chevron-left", "Önceki hafta", onPrevious)}
      <Text style={styles.label} accessibilityRole="header">
        {formatWeekLabel(weekStart)}
      </Text>
      {arrow("chevron-right", "Sonraki hafta", onNext)}
      {isCurrentWeek ? null : (
        <Pressable
          accessibilityRole="button"
          accessibilityLabel="Bu hafta"
          onPress={onToday}
          hitSlop={8}
          style={({ pressed }) => [styles.today, pressed && styles.pressed]}
        >
          <Text style={styles.todayText}>Bu hafta</Text>
        </Pressable>
      )}
    </View>
  );
}

const useStyles = createStyles((theme) =>
  StyleSheet.create({
    row: { flexDirection: "row", alignItems: "center" },
    arrow: {
      width: theme.minTouchTarget,
      height: theme.minTouchTarget,
      alignItems: "center",
      justifyContent: "center",
    },
    pressed: { opacity: 0.6 },
    label: {
      color: theme.colors.textPrimary,
      fontSize: theme.fontSize.md,
      fontWeight: theme.fontWeight.semibold,
    },
    today: { marginLeft: "auto", paddingHorizontal: theme.spacing[2] },
    todayText: {
      color: theme.colors.primary,
      fontSize: theme.fontSize.sm,
      fontWeight: theme.fontWeight.semibold,
    },
  }),
);
