/** İlan ekranlarının ortak düğme, mesaj ve durum stilleri. */
import { StyleSheet } from "react-native";

import { createStyles } from "@/theme";

export const useSharedStyles = createStyles((theme) =>
  StyleSheet.create({
    container: {
      flex: 1,
      backgroundColor: theme.colors.background,
    },
    center: {
      flex: 1,
      alignItems: "center",
      justifyContent: "center",
      padding: theme.spacing[4],
      gap: theme.spacing[3],
    },
    primaryButton: {
      minHeight: theme.minTouchTarget,
      alignItems: "center",
      justifyContent: "center",
      paddingHorizontal: theme.spacing[4],
      borderRadius: theme.spacing[2],
      backgroundColor: theme.colors.primary,
    },
    primaryButtonText: {
      color: theme.colors.primaryContrast,
      fontSize: theme.fontSize.md,
      fontWeight: theme.fontWeight.bold,
    },
    secondaryButton: {
      minHeight: theme.minTouchTarget,
      alignItems: "center",
      justifyContent: "center",
      paddingHorizontal: theme.spacing[4],
      borderRadius: theme.spacing[2],
      borderWidth: 1,
      borderColor: theme.colors.primary,
      backgroundColor: theme.colors.surface,
    },
    secondaryButtonText: {
      color: theme.colors.primary,
      fontSize: theme.fontSize.md,
      fontWeight: theme.fontWeight.semibold,
    },
    dangerButton: {
      minHeight: theme.minTouchTarget,
      alignItems: "center",
      justifyContent: "center",
      paddingHorizontal: theme.spacing[4],
      borderRadius: theme.spacing[2],
      borderWidth: 1,
      borderColor: theme.colors.error,
      backgroundColor: theme.colors.surface,
    },
    dangerButtonText: {
      color: theme.colors.error,
      fontSize: theme.fontSize.md,
      fontWeight: theme.fontWeight.semibold,
    },
    disabled: {
      opacity: 0.5,
    },
    errorText: {
      color: theme.colors.error,
      fontSize: theme.fontSize.sm,
    },
    infoText: {
      color: theme.colors.textSecondary,
      fontSize: theme.fontSize.sm,
    },
    emptyText: {
      color: theme.colors.textSecondary,
      fontSize: theme.fontSize.md,
      textAlign: "center",
    },
  }),
);
