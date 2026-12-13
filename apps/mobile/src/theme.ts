/**
 * `@hiveitu/tokens` değerlerinin React Native'e tek eşleme noktası. Ekranlar renk, boşluk ve
 * yazı değerlerini buradan alır; sabit değer yazılmaz.
 */
import { semanticColors, spacing, typography } from "@hiveitu/tokens";
import { StyleSheet, type TextStyle } from "react-native";

type FontWeightName = keyof typeof typography.fontWeight;

// React Native kalınlığı metin olarak ister ("700"); token'lar sayı tutar.
const fontWeight = Object.fromEntries(
  Object.entries(typography.fontWeight).map(([name, value]) => [name, String(value)]),
) as Record<FontWeightName, NonNullable<TextStyle["fontWeight"]>>;

export const theme = {
  colors: semanticColors,
  spacing,
  fontSize: typography.fontSize,
  fontWeight,
  fontFamily: typography.fontFamily.native,
  /** Dokunma hedefi alt sınırı (apps/mobile/AGENTS.md). */
  minTouchTarget: 44,
} as const;

/** Henüz içeriği olmayan sekme ve giriş ekranlarının ortak düzeni. */
export const placeholderStyles = StyleSheet.create({
  container: {
    flex: 1,
    alignItems: "center",
    justifyContent: "center",
    padding: theme.spacing[4],
    gap: theme.spacing[2],
    backgroundColor: theme.colors.background,
  },
  title: {
    color: theme.colors.primary,
    fontSize: theme.fontSize.xl,
    fontWeight: theme.fontWeight.bold,
  },
  body: {
    color: theme.colors.textSecondary,
    fontSize: theme.fontSize.md,
    textAlign: "center",
  },
});
