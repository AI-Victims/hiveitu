/** Rozet ekranlarının ortak stilleri. */
import { StyleSheet } from "react-native";

import { createStyles } from "@/theme";

export const useSharedStyles = createStyles((theme) =>
  StyleSheet.create({
    container: {
      flex: 1,
      backgroundColor: theme.colors.background,
    },
    content: {
      padding: theme.spacing[4],
      gap: theme.spacing[4],
    },
    header: {
      gap: theme.spacing[4],
    },
    center: {
      flex: 1,
      alignItems: "center",
      justifyContent: "center",
      padding: theme.spacing[4],
      gap: theme.spacing[3],
      backgroundColor: theme.colors.background,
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
    body: {
      color: theme.colors.textPrimary,
      fontSize: theme.fontSize.md,
    },
    secondary: {
      color: theme.colors.textSecondary,
      fontSize: theme.fontSize.sm,
    },
    errorText: {
      color: theme.colors.error,
      fontSize: theme.fontSize.md,
      textAlign: "center",
    },
    banner: {
      padding: theme.spacing[3],
      borderRadius: theme.spacing[2],
      borderWidth: 1,
      borderColor: theme.colors.warning,
      backgroundColor: theme.colors.surface,
    },
    bannerText: {
      color: theme.colors.textPrimary,
      fontSize: theme.fontSize.sm,
    },
    sectionTitle: {
      color: theme.colors.primary,
      fontSize: theme.fontSize.lg,
      fontWeight: theme.fontWeight.bold,
    },
    row: {
      flexDirection: "row",
      alignItems: "center",
      gap: theme.spacing[3],
      paddingVertical: theme.spacing[3],
      borderBottomWidth: StyleSheet.hairlineWidth,
      borderBottomColor: theme.colors.border,
    },
    rowText: {
      flex: 1,
      gap: theme.spacing[1],
    },
    rowTitle: {
      color: theme.colors.textPrimary,
      fontSize: theme.fontSize.md,
      fontWeight: theme.fontWeight.semibold,
    },
  }),
);
