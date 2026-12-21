import MaterialCommunityIcons from "@expo/vector-icons/MaterialCommunityIcons";
import type { ReactNode } from "react";
import { Pressable, StyleSheet, Text, View } from "react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";

import { createStyles, useTheme } from "@/theme";

import { useShell } from "./shell/ShellContext";

/**
 * X tarzı üst çubuk (#362): ortada başlık, sağda hızlı geçiş düğmesi (ya da ekrana özel eylem).
 * Ekranın üst güvenli alanını kendisi bırakır.
 */
export function AppHeader({ title, right }: { title: string; right?: ReactNode }) {
  const styles = useStyles();
  const theme = useTheme();
  const insets = useSafeAreaInsets();
  const { openQuick } = useShell();

  return (
    <View style={[styles.bar, { paddingTop: insets.top }]}>
      <View style={styles.row}>
        <View style={styles.side} />
        <Text style={styles.title} accessibilityRole="header" numberOfLines={1}>
          {title}
        </Text>
        <View style={[styles.side, styles.right]}>
          {right ?? (
            <Pressable
              style={styles.quickButton}
              accessibilityRole="button"
              accessibilityLabel="Hızlı geçiş menüsünü aç"
              onPress={openQuick}
              hitSlop={4}
            >
              <MaterialCommunityIcons
                name="view-grid-outline"
                size={24}
                style={{ color: theme.colors.textPrimary }}
                accessibilityElementsHidden
                importantForAccessibility="no"
              />
            </Pressable>
          )}
        </View>
      </View>
    </View>
  );
}

const useStyles = createStyles((theme) =>
  StyleSheet.create({
    bar: {
      backgroundColor: theme.colors.background,
      borderBottomWidth: StyleSheet.hairlineWidth,
      borderColor: theme.colors.border,
    },
    row: {
      minHeight: theme.minTouchTarget + theme.spacing[2],
      flexDirection: "row",
      alignItems: "center",
      paddingHorizontal: theme.spacing[4],
    },
    side: {
      width: theme.minTouchTarget,
      height: theme.minTouchTarget,
      justifyContent: "center",
    },
    quickButton: {
      width: theme.minTouchTarget,
      height: theme.minTouchTarget,
      alignItems: "center",
      justifyContent: "center",
    },
    right: {
      alignItems: "flex-end",
    },
    title: {
      flex: 1,
      textAlign: "center",
      color: theme.colors.textPrimary,
      fontSize: theme.fontSize.lg,
      fontWeight: theme.fontWeight.bold,
    },
  }),
);
