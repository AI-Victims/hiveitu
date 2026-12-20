import type { ReactNode } from "react";
import { Pressable, StyleSheet, Text, View } from "react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";

import { useMe } from "@/features/profile";
import { createStyles } from "@/theme";

import { Avatar } from "./Avatar";
import { useShell } from "./shell/ShellContext";

/**
 * X tarzı üst çubuk (#362): solda profil avatarı (dokununca yan menü açılır), ortada başlık,
 * sağda isteğe bağlı bir eylem. Ekranın üst güvenli alanını kendisi bırakır.
 */
export function AppHeader({ title, right }: { title: string; right?: ReactNode }) {
  const styles = useStyles();
  const insets = useSafeAreaInsets();
  const me = useMe();
  const { openDrawer } = useShell();

  return (
    <View style={[styles.bar, { paddingTop: insets.top }]}>
      <View style={styles.row}>
        <Pressable
          style={styles.side}
          accessibilityRole="button"
          accessibilityLabel="Menüyü aç"
          onPress={openDrawer}
          hitSlop={4}
        >
          <Avatar name={me.data?.full_name} size={32} />
        </Pressable>
        <Text style={styles.title} accessibilityRole="header" numberOfLines={1}>
          {title}
        </Text>
        <View style={[styles.side, styles.right]}>{right}</View>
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
