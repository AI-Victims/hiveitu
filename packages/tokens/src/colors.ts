export const colors = {
  ituNavy: "#002855",
  ituNavyDark: "#001B3A",
  ituNavyLight: "#1F4E79",
  ituNavySoft: "#3A6EA5",
  ituYellow: "#FFB81C",
  ituYellowDark: "#E09E00",
  ituYellowLight: "#FFD166",
  white: "#FFFFFF",
  black: "#000000",
  background: "#F5F7FA",
  surface: "#FFFFFF",
  textPrimary: "#0B1F33",
  textSecondary: "#4A5A6A",
  border: "#D9E1E8",
  success: "#2E7D32",
  warning: "#ED6C02",
  error: "#C62828",
  info: "#0288D1",
  scrim: "#5B7083",

  // Açık şema (X tarzı: beyaz zemin, ince ayırıcılar)
  lightSurface: "#F7F9FA",
  lightTextPrimary: "#0F1419",
  lightTextSecondary: "#536471",
  lightBorder: "#EFF3F4",

  // Koyu şemalar (siyah ve lacivert) ortak tonları
  darkTextPrimary: "#E7E9EA",
  darkTextSecondary: "#8B98A5",
  darkSuccess: "#00BA7C",
  darkWarning: "#FFAD1F",
  darkError: "#F4212E",
  darkInfo: "#4CB3F5",

  // Koyu (tam siyah, OLED)
  darkSurface: "#16181C",
  darkBorder: "#2F3336",

  // Lacivert (İTÜ lacivertine çalan koyu ton)
  dimBackground: "#0A1628",
  dimSurface: "#13223A",
  dimTextPrimary: "#F7F9F9",
  dimBorder: "#24354D",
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

/**
 * Kullanıcının seçebildiği renk şemaları (#361).
 *
 * - `light`: açık tema.
 * - `dark`: tam siyah koyu tema (OLED ekranda pil dostu).
 * - `dim`: İTÜ lacivertine çalan koyu tema.
 *
 * Her şema aynı anahtarları taşır; ekranlar renkleri şemadan bağımsız adlarla kullanır.
 * Koyu şemalarda vurgu (`primary`) İTÜ sarısıdır, çünkü lacivert koyu zeminde okunmaz.
 * `scrim`, yan menü açıkken içeriğin üstüne gelen yarı saydam katmanın rengidir; saydamlığı
 * `scrimOpacity` verir.
 */
export const colorSchemes = {
  light: {
    primary: colors.ituNavy,
    primaryContrast: colors.white,
    secondary: colors.ituYellow,
    secondaryContrast: colors.lightTextPrimary,
    background: colors.white,
    surface: colors.lightSurface,
    textPrimary: colors.lightTextPrimary,
    textSecondary: colors.lightTextSecondary,
    border: colors.lightBorder,
    success: colors.success,
    warning: colors.warning,
    error: colors.error,
    errorContrast: colors.white,
    info: colors.info,
    scrim: colors.scrim,
  },
  dark: {
    primary: colors.ituYellow,
    primaryContrast: colors.lightTextPrimary,
    secondary: colors.ituNavyLight,
    secondaryContrast: colors.white,
    background: colors.black,
    surface: colors.darkSurface,
    textPrimary: colors.darkTextPrimary,
    textSecondary: colors.darkTextSecondary,
    border: colors.darkBorder,
    success: colors.darkSuccess,
    warning: colors.darkWarning,
    error: colors.darkError,
    errorContrast: colors.white,
    info: colors.darkInfo,
    scrim: colors.scrim,
  },
  dim: {
    primary: colors.ituYellow,
    primaryContrast: colors.lightTextPrimary,
    secondary: colors.ituNavySoft,
    secondaryContrast: colors.white,
    background: colors.dimBackground,
    surface: colors.dimSurface,
    textPrimary: colors.dimTextPrimary,
    textSecondary: colors.darkTextSecondary,
    border: colors.dimBorder,
    success: colors.darkSuccess,
    warning: colors.darkWarning,
    error: colors.darkError,
    errorContrast: colors.white,
    info: colors.darkInfo,
    scrim: colors.scrim,
  },
} as const;

/** Yan menü arkasındaki katmanın saydamlığı (0-1). */
export const scrimOpacity = 0.4;

export type ColorToken = keyof typeof colors;
export type ColorSchemeName = keyof typeof colorSchemes;
export type SchemeColors = { readonly [K in keyof typeof colorSchemes.light]: string };
export const colorSchemeNames = Object.keys(colorSchemes) as ColorSchemeName[];
