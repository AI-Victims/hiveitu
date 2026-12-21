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

const darkStatus = {
  success: "rgb(154, 214, 180)",
  warning: "rgb(229, 184, 92)",
  error: "rgb(226, 142, 134)",
  errorContrast: "rgb(30, 20, 16)",
  info: "rgb(126, 174, 194)",
  scrim: "rgb(22, 24, 28)",
  successSoftBg: "rgba(110, 185, 145, 0.14)",
  successSoftText: "rgb(154, 214, 180)",
  neutralSoftBg: "rgba(170, 173, 178, 0.16)",
  neutralSoftText: "rgb(205, 207, 212)",
  shadow: "rgba(12, 12, 14, 0.45)",
} as const;

const lightStatus = {
  success: "rgb(43, 112, 82)",
  warning: "rgb(143, 96, 14)",
  error: "rgb(158, 72, 60)",
  errorContrast: "rgb(251, 249, 244)",
  info: "rgb(51, 102, 125)",
  scrim: "rgb(24, 26, 30)",
  successSoftBg: "rgba(43, 112, 82, 0.12)",
  successSoftText: "rgb(33, 92, 66)",
  neutralSoftBg: "rgba(100, 96, 88, 0.10)",
  neutralSoftText: "rgb(80, 76, 68)",
  shadow: "rgba(28, 27, 24, 0.18)",
} as const;

const kehribarLight = {
  primary: "rgb(143, 96, 14)",
  primaryContrast: "rgb(251, 249, 244)",
  secondary: "rgb(143, 96, 14)",
  secondaryContrast: "rgb(251, 249, 244)",
  background: "rgb(243, 241, 235)",
  surface: "rgb(251, 249, 244)",
  surfaceElevated: "rgb(235, 231, 222)",
  textPrimary: "rgb(28, 27, 24)",
  textSecondary: "rgb(97, 94, 86)",
  border: "rgb(214, 208, 198)",
  ...lightStatus,
} as const;

const kehribarDark = {
  primary: "rgb(229, 184, 92)",
  primaryContrast: "rgb(24, 22, 18)",
  secondary: "rgb(229, 184, 92)",
  secondaryContrast: "rgb(24, 22, 18)",
  background: "rgb(20, 21, 24)",
  surface: "rgb(29, 31, 35)",
  surfaceElevated: "rgb(39, 42, 47)",
  textPrimary: "rgb(236, 234, 229)",
  textSecondary: "rgb(159, 163, 170)",
  border: "rgb(58, 61, 67)",
  ...darkStatus,
} as const;

const adacayiLight = {
  primary: "rgb(43, 112, 82)",
  primaryContrast: "rgb(248, 251, 249)",
  secondary: "rgb(43, 112, 82)",
  secondaryContrast: "rgb(248, 251, 249)",
  background: "rgb(241, 244, 239)",
  surface: "rgb(250, 251, 248)",
  surfaceElevated: "rgb(229, 234, 226)",
  textPrimary: "rgb(26, 33, 29)",
  textSecondary: "rgb(87, 100, 92)",
  border: "rgb(206, 215, 205)",
  ...lightStatus,
} as const;

const adacayiDark = {
  primary: "rgb(122, 184, 150)",
  primaryContrast: "rgb(18, 28, 22)",
  secondary: "rgb(122, 184, 150)",
  secondaryContrast: "rgb(18, 28, 22)",
  background: "rgb(20, 24, 22)",
  surface: "rgb(28, 34, 31)",
  surfaceElevated: "rgb(38, 46, 42)",
  textPrimary: "rgb(232, 237, 234)",
  textSecondary: "rgb(154, 168, 160)",
  border: "rgb(56, 65, 60)",
  ...darkStatus,
} as const;

const arduvazLight = {
  primary: "rgb(51, 102, 125)",
  primaryContrast: "rgb(248, 250, 252)",
  secondary: "rgb(51, 102, 125)",
  secondaryContrast: "rgb(248, 250, 252)",
  background: "rgb(241, 243, 245)",
  surface: "rgb(250, 251, 252)",
  surfaceElevated: "rgb(228, 232, 237)",
  textPrimary: "rgb(27, 32, 39)",
  textSecondary: "rgb(88, 99, 112)",
  border: "rgb(207, 214, 222)",
  ...lightStatus,
} as const;

const arduvazDark = {
  primary: "rgb(126, 174, 194)",
  primaryContrast: "rgb(17, 25, 30)",
  secondary: "rgb(126, 174, 194)",
  secondaryContrast: "rgb(17, 25, 30)",
  background: "rgb(21, 24, 29)",
  surface: "rgb(30, 34, 41)",
  surfaceElevated: "rgb(41, 47, 56)",
  textPrimary: "rgb(232, 235, 240)",
  textSecondary: "rgb(154, 165, 179)",
  border: "rgb(60, 68, 80)",
  ...darkStatus,
} as const;

const kiremitLight = {
  primary: "rgb(156, 78, 50)",
  primaryContrast: "rgb(251, 247, 243)",
  secondary: "rgb(156, 78, 50)",
  secondaryContrast: "rgb(251, 247, 243)",
  background: "rgb(245, 240, 234)",
  surface: "rgb(252, 249, 245)",
  surfaceElevated: "rgb(234, 226, 217)",
  textPrimary: "rgb(34, 28, 25)",
  textSecondary: "rgb(104, 90, 82)",
  border: "rgb(216, 206, 196)",
  ...lightStatus,
} as const;

const kiremitDark = {
  primary: "rgb(214, 141, 108)",
  primaryContrast: "rgb(30, 20, 16)",
  secondary: "rgb(214, 141, 108)",
  secondaryContrast: "rgb(30, 20, 16)",
  background: "rgb(25, 22, 20)",
  surface: "rgb(35, 30, 28)",
  surfaceElevated: "rgb(47, 40, 37)",
  textPrimary: "rgb(239, 233, 227)",
  textSecondary: "rgb(174, 159, 150)",
  border: "rgb(67, 58, 52)",
  ...darkStatus,
} as const;

const tasLight = {
  primary: "rgb(72, 70, 66)",
  primaryContrast: "rgb(249, 248, 245)",
  secondary: "rgb(72, 70, 66)",
  secondaryContrast: "rgb(249, 248, 245)",
  background: "rgb(242, 241, 238)",
  surface: "rgb(250, 249, 247)",
  surfaceElevated: "rgb(231, 229, 224)",
  textPrimary: "rgb(28, 27, 26)",
  textSecondary: "rgb(96, 94, 89)",
  border: "rgb(212, 209, 203)",
  ...lightStatus,
} as const;

const tasDark = {
  primary: "rgb(206, 202, 193)",
  primaryContrast: "rgb(24, 23, 22)",
  secondary: "rgb(206, 202, 193)",
  secondaryContrast: "rgb(24, 23, 22)",
  background: "rgb(21, 21, 20)",
  surface: "rgb(31, 30, 29)",
  surfaceElevated: "rgb(43, 42, 40)",
  textPrimary: "rgb(236, 234, 230)",
  textSecondary: "rgb(164, 161, 156)",
  border: "rgb(62, 60, 58)",
  ...darkStatus,
} as const;

const zeytinLight = {
  primary: "rgb(84, 98, 44)",
  primaryContrast: "rgb(249, 250, 244)",
  secondary: "rgb(84, 98, 44)",
  secondaryContrast: "rgb(249, 250, 244)",
  background: "rgb(242, 243, 237)",
  surface: "rgb(250, 251, 246)",
  surfaceElevated: "rgb(230, 232, 221)",
  textPrimary: "rgb(30, 32, 24)",
  textSecondary: "rgb(92, 97, 79)",
  border: "rgb(211, 214, 202)",
  ...lightStatus,
} as const;

const zeytinDark = {
  primary: "rgb(168, 184, 114)",
  primaryContrast: "rgb(24, 26, 18)",
  secondary: "rgb(168, 184, 114)",
  secondaryContrast: "rgb(24, 26, 18)",
  background: "rgb(22, 23, 19)",
  surface: "rgb(31, 33, 27)",
  surfaceElevated: "rgb(42, 45, 36)",
  textPrimary: "rgb(234, 236, 226)",
  textSecondary: "rgb(161, 166, 148)",
  border: "rgb(60, 64, 52)",
  ...darkStatus,
} as const;

const kiyiLight = {
  primary: "rgb(34, 104, 104)",
  primaryContrast: "rgb(247, 251, 251)",
  secondary: "rgb(34, 104, 104)",
  secondaryContrast: "rgb(247, 251, 251)",
  background: "rgb(239, 244, 243)",
  surface: "rgb(249, 251, 251)",
  surfaceElevated: "rgb(225, 234, 233)",
  textPrimary: "rgb(24, 34, 35)",
  textSecondary: "rgb(82, 100, 101)",
  border: "rgb(204, 214, 213)",
  ...lightStatus,
} as const;

const kiyiDark = {
  primary: "rgb(112, 184, 180)",
  primaryContrast: "rgb(16, 26, 26)",
  secondary: "rgb(112, 184, 180)",
  secondaryContrast: "rgb(16, 26, 26)",
  background: "rgb(19, 25, 26)",
  surface: "rgb(27, 35, 36)",
  surfaceElevated: "rgb(37, 48, 49)",
  textPrimary: "rgb(230, 238, 238)",
  textSecondary: "rgb(151, 169, 170)",
  border: "rgb(52, 65, 66)",
  ...darkStatus,
} as const;

const civitLight = {
  primary: "rgb(64, 84, 146)",
  primaryContrast: "rgb(248, 250, 253)",
  secondary: "rgb(64, 84, 146)",
  secondaryContrast: "rgb(248, 250, 253)",
  background: "rgb(240, 242, 247)",
  surface: "rgb(249, 250, 253)",
  surfaceElevated: "rgb(227, 231, 240)",
  textPrimary: "rgb(25, 29, 41)",
  textSecondary: "rgb(86, 94, 118)",
  border: "rgb(204, 210, 223)",
  ...lightStatus,
} as const;

const civitDark = {
  primary: "rgb(138, 160, 218)",
  primaryContrast: "rgb(18, 22, 34)",
  secondary: "rgb(138, 160, 218)",
  secondaryContrast: "rgb(18, 22, 34)",
  background: "rgb(20, 22, 29)",
  surface: "rgb(29, 32, 42)",
  surfaceElevated: "rgb(39, 44, 57)",
  textPrimary: "rgb(231, 234, 242)",
  textSecondary: "rgb(154, 162, 184)",
  border: "rgb(54, 61, 78)",
  ...darkStatus,
} as const;

const murdumLight = {
  primary: "rgb(102, 74, 146)",
  primaryContrast: "rgb(249, 247, 252)",
  secondary: "rgb(102, 74, 146)",
  secondaryContrast: "rgb(249, 247, 252)",
  background: "rgb(242, 240, 246)",
  surface: "rgb(250, 249, 252)",
  surfaceElevated: "rgb(230, 226, 237)",
  textPrimary: "rgb(31, 27, 39)",
  textSecondary: "rgb(96, 88, 112)",
  border: "rgb(210, 205, 219)",
  ...lightStatus,
} as const;

const murdumDark = {
  primary: "rgb(176, 152, 214)",
  primaryContrast: "rgb(26, 20, 34)",
  secondary: "rgb(176, 152, 214)",
  secondaryContrast: "rgb(26, 20, 34)",
  background: "rgb(23, 21, 27)",
  surface: "rgb(33, 30, 39)",
  surfaceElevated: "rgb(45, 41, 53)",
  textPrimary: "rgb(235, 232, 241)",
  textSecondary: "rgb(164, 157, 179)",
  border: "rgb(61, 56, 71)",
  ...darkStatus,
} as const;

const gulkurusuLight = {
  primary: "rgb(148, 72, 92)",
  primaryContrast: "rgb(251, 247, 249)",
  secondary: "rgb(148, 72, 92)",
  secondaryContrast: "rgb(251, 247, 249)",
  background: "rgb(245, 240, 242)",
  surface: "rgb(252, 249, 250)",
  surfaceElevated: "rgb(234, 225, 229)",
  textPrimary: "rgb(36, 27, 31)",
  textSecondary: "rgb(106, 86, 95)",
  border: "rgb(215, 207, 212)",
  ...lightStatus,
} as const;

const gulkurusuDark = {
  primary: "rgb(214, 146, 162)",
  primaryContrast: "rgb(30, 20, 24)",
  secondary: "rgb(214, 146, 162)",
  secondaryContrast: "rgb(30, 20, 24)",
  background: "rgb(25, 22, 24)",
  surface: "rgb(35, 30, 33)",
  surfaceElevated: "rgb(47, 40, 44)",
  textPrimary: "rgb(239, 232, 235)",
  textSecondary: "rgb(174, 157, 165)",
  border: "rgb(64, 56, 61)",
  ...darkStatus,
} as const;

const visneLight = {
  primary: "rgb(154, 56, 62)",
  primaryContrast: "rgb(251, 247, 247)",
  secondary: "rgb(154, 56, 62)",
  secondaryContrast: "rgb(251, 247, 247)",
  background: "rgb(245, 241, 240)",
  surface: "rgb(252, 249, 248)",
  surfaceElevated: "rgb(234, 226, 225)",
  textPrimary: "rgb(36, 28, 28)",
  textSecondary: "rgb(107, 88, 88)",
  border: "rgb(215, 207, 206)",
  ...lightStatus,
} as const;

const visneDark = {
  primary: "rgb(218, 118, 122)",
  primaryContrast: "rgb(30, 18, 19)",
  secondary: "rgb(218, 118, 122)",
  secondaryContrast: "rgb(30, 18, 19)",
  background: "rgb(24, 22, 22)",
  surface: "rgb(34, 30, 31)",
  surfaceElevated: "rgb(46, 40, 41)",
  textPrimary: "rgb(238, 232, 232)",
  textSecondary: "rgb(172, 158, 159)",
  border: "rgb(63, 55, 56)",
  ...darkStatus,
} as const;

const cevizLight = {
  primary: "rgb(122, 86, 44)",
  primaryContrast: "rgb(251, 248, 242)",
  secondary: "rgb(122, 86, 44)",
  secondaryContrast: "rgb(251, 248, 242)",
  background: "rgb(244, 240, 232)",
  surface: "rgb(251, 249, 243)",
  surfaceElevated: "rgb(232, 225, 212)",
  textPrimary: "rgb(35, 29, 23)",
  textSecondary: "rgb(104, 92, 76)",
  border: "rgb(213, 206, 193)",
  ...lightStatus,
} as const;

const cevizDark = {
  primary: "rgb(202, 168, 122)",
  primaryContrast: "rgb(26, 21, 15)",
  secondary: "rgb(202, 168, 122)",
  secondaryContrast: "rgb(26, 21, 15)",
  background: "rgb(24, 22, 19)",
  surface: "rgb(34, 30, 26)",
  surfaceElevated: "rgb(46, 41, 35)",
  textPrimary: "rgb(238, 233, 224)",
  textSecondary: "rgb(170, 160, 146)",
  border: "rgb(62, 56, 48)",
  ...darkStatus,
} as const;

/**
 * Kullanıcının seçebildiği renk temaları.
 *
 * Her palet bir açık (`light`) ve bir koyu (`dark`) şema taşır. Üç yüzey kademesi vardır:
 * `background` (60%), `surface` / `surfaceElevated` (30%), vurgu ve durum renkleri (10%).
 * Durum rozetleri düşük opaklıklı `*SoftBg` zemin ve `*SoftText` metin kullanır.
 */
export const colorPalettes = {
  kehribar: { label: "Kehribar", light: kehribarLight, dark: kehribarDark },
  adacayi: { label: "Adaçayı", light: adacayiLight, dark: adacayiDark },
  arduvaz: { label: "Arduvaz", light: arduvazLight, dark: arduvazDark },
  kiremit: { label: "Kiremit", light: kiremitLight, dark: kiremitDark },
  tas: { label: "Taş", light: tasLight, dark: tasDark },
  zeytin: { label: "Zeytin", light: zeytinLight, dark: zeytinDark },
  kiyi: { label: "Kıyı", light: kiyiLight, dark: kiyiDark },
  civit: { label: "Çivit", light: civitLight, dark: civitDark },
  murdum: { label: "Mürdüm", light: murdumLight, dark: murdumDark },
  gulkurusu: { label: "Gülkurusu", light: gulkurusuLight, dark: gulkurusuDark },
  visne: { label: "Vişne", light: visneLight, dark: visneDark },
  ceviz: { label: "Ceviz", light: cevizLight, dark: cevizDark },
} as const;

export type ThemePaletteName = keyof typeof colorPalettes;
export type ColorSchemeMode = "light" | "dark";
export type ThemeColorSchemeName = `${ThemePaletteName}-${ColorSchemeMode}`;
/**
 * @deprecated Geçiş dönemi: eski mobil tüketiciler `light` / `dark` / `dim` adlarını kullanıyor.
 * Yeni kod `ThemeColorSchemeName` (ör. `kehribar-light`) kullanmalı; #387 sonrası kaldırılabilir.
 */
export type LegacyColorSchemeName = "light" | "dark" | "dim";
export type ColorSchemeName = ThemeColorSchemeName | LegacyColorSchemeName;
export type SchemeColors = {
  readonly [K in keyof typeof colorPalettes.kehribar.light]: string;
};

const paletteSchemes = {
  "kehribar-light": colorPalettes.kehribar.light,
  "kehribar-dark": colorPalettes.kehribar.dark,
  "adacayi-light": colorPalettes.adacayi.light,
  "adacayi-dark": colorPalettes.adacayi.dark,
  "arduvaz-light": colorPalettes.arduvaz.light,
  "arduvaz-dark": colorPalettes.arduvaz.dark,
  "kiremit-light": colorPalettes.kiremit.light,
  "kiremit-dark": colorPalettes.kiremit.dark,
  "tas-light": colorPalettes.tas.light,
  "tas-dark": colorPalettes.tas.dark,
  "zeytin-light": colorPalettes.zeytin.light,
  "zeytin-dark": colorPalettes.zeytin.dark,
  "kiyi-light": colorPalettes.kiyi.light,
  "kiyi-dark": colorPalettes.kiyi.dark,
  "civit-light": colorPalettes.civit.light,
  "civit-dark": colorPalettes.civit.dark,
  "murdum-light": colorPalettes.murdum.light,
  "murdum-dark": colorPalettes.murdum.dark,
  "gulkurusu-light": colorPalettes.gulkurusu.light,
  "gulkurusu-dark": colorPalettes.gulkurusu.dark,
  "visne-light": colorPalettes.visne.light,
  "visne-dark": colorPalettes.visne.dark,
  "ceviz-light": colorPalettes.ceviz.light,
  "ceviz-dark": colorPalettes.ceviz.dark,
} as const satisfies Record<ThemeColorSchemeName, SchemeColors>;

export const colorSchemes = {
  ...paletteSchemes,
  // Geçici geriye dönük alias'lar (eski mobil tüketiciler); yeni kod paletteSchemes adlarını kullanır.
  light: paletteSchemes["kehribar-light"],
  dark: paletteSchemes["kehribar-dark"],
  dim: paletteSchemes["arduvaz-dark"],
} as const;

/** Yan menü arkasındaki katmanın saydamlığı (0-1). */
export const scrimOpacity = 0.4;

export type ColorToken = keyof typeof colors;
export const colorSchemeNames = Object.keys(paletteSchemes) as ThemeColorSchemeName[];
export const colorPaletteNames = Object.keys(colorPalettes) as ThemePaletteName[];

/** Görünüm panelinde sade renk kutucuklarıyla sunulan dört tema. */
export const appearancePaletteNames = [
  "kehribar",
  "tas",
  "visne",
  "civit",
] as const satisfies readonly ThemePaletteName[];
