export const colors = {
  ituNavy: "#002855",
  ituNavyDark: "#001B3A",
  ituNavyLight: "#1F4E79",
  ituYellow: "#FFB81C",
  ituYellowDark: "#E09E00",
  ituYellowLight: "#FFD166",
  white: "#FFFFFF",
  background: "#F5F7FA",
  surface: "#FFFFFF",
  textPrimary: "#0B1F33",
  textSecondary: "#4A5A6A",
  border: "#D9E1E8",
  success: "#2E7D32",
  warning: "#ED6C02",
  error: "#C62828",
  info: "#0288D1",
} as const;

export const semanticColors = {
  primary: colors.ituNavy,
  primaryContrast: colors.white,
  secondary: colors.ituYellow,
  secondaryContrast: colors.textPrimary,
  background: colors.background,
  surface: colors.surface,
  textPrimary: colors.textPrimary,
  textSecondary: colors.textSecondary,
  border: colors.border,
  success: colors.success,
  warning: colors.warning,
  error: colors.error,
  info: colors.info,
} as const;

export type ColorToken = keyof typeof colors;
