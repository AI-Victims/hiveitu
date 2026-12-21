/**
 * `@hiveitu/tokens` değerlerinin React Native'e tek eşleme noktası. Ekranlar renk, boşluk ve
 * yazı değerlerini buradan alır; sabit değer yazılmaz.
 *
 * Renkler kullanıcının seçtiği 12 palet ve moda göre değişir (#362). Bileşenler renkleri ve yazı
 * token'larını `useTheme()` üzerinden alır; büyük metin tercihi aynı token'ları ölçekler. Stil
 * tabloları `createStyles(t => StyleSheet.create(...))` ile tanımlanır; her şema
 * için bir kez oluşturulur ve önbellekte tutulur. Tablodaki yazı stillerine uygulama fontu
 * otomatik eklenir (`withAppFont`).
 */
import {
  colorSchemes,
  scrimOpacity,
  spacing,
  typography,
  type ColorSchemeName,
  type SchemeColors,
} from "@hiveitu/tokens";
import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useRef,
  useState,
  type ReactNode,
} from "react";
import { StyleSheet, useColorScheme, type TextStyle } from "react-native";

import {
  DEFAULT_THEME_PREFERENCE,
  themePreferenceStore,
  type ThemePreference,
  type ThemePreferenceStore,
} from "@/lib/themePreference";

type FontWeightName = keyof typeof typography.fontWeight;

// React Native kalınlığı metin olarak ister ("700"); token'lar sayı tutar.
const fontWeight = Object.fromEntries(
  Object.entries(typography.fontWeight).map(([name, value]) => [name, String(value)]),
) as Record<FontWeightName, NonNullable<TextStyle["fontWeight"]>>;

/**
 * Uygulama fontu Plus Jakarta Sans (#366). React Native'de özel fontlar `fontWeight` ile
 * kalınlaşmaz; her kalınlık ayrı bir dosya (aile adı) ister. Aile adları kökteki
 * `useAppFonts()` ile yüklenen dosyaların adlarıdır.
 */
export const fontFaces: Record<FontWeightName, string> = {
  regular: "PlusJakartaSans_400Regular",
  medium: "PlusJakartaSans_500Medium",
  semibold: "PlusJakartaSans_600SemiBold",
  bold: "PlusJakartaSans_700Bold",
};

const faceByWeight = new Map<string, string>(
  (Object.keys(fontFaces) as FontWeightName[]).map((name) => [String(fontWeight[name]), fontFaces[name]]),
);

/** Bir kalınlık değerine ("700", "bold" …) karşılık gelen font dosyası. */
export function fontFaceFor(weight: TextStyle["fontWeight"] | undefined): string {
  if (weight === undefined || weight === "normal") return fontFaces.regular;
  if (weight === "bold") return fontFaces.bold;
  return faceByWeight.get(String(weight)) ?? fontFaces.regular;
}

/**
 * Stil tablosundaki yazı stillerine (fontSize ya da fontWeight içerenler) uygulama fontunu
 * ekler: kalınlık, karşılık gelen dosyaya çevrilir ve `fontWeight` kaldırılır (Android'de
 * özel fontla birlikte verilen kalınlık yapay kalınlaştırmaya yol açar). Açıkça
 * `fontFamily` verilmiş stiller olduğu gibi kalır.
 */
export function withAppFont<T>(styles: T): T {
  if (styles === null || typeof styles !== "object") return styles;
  const out: Record<string, unknown> = {};
  for (const [key, value] of Object.entries(styles as Record<string, unknown>)) {
    out[key] = isTextStyle(value) ? applyFace(value) : value;
  }
  return out as T;
}

function isTextStyle(value: unknown): value is TextStyle {
  return (
    value !== null &&
    typeof value === "object" &&
    !("fontFamily" in value) &&
    ("fontSize" in value || "fontWeight" in value)
  );
}

function applyFace({ fontWeight: weight, ...rest }: TextStyle): TextStyle {
  return { ...rest, fontFamily: fontFaceFor(weight) };
}

/** Şemadan bağımsız değerler: boşluk, yazı ve dokunma hedefi. */
export const theme = {
  spacing,
  fontSize: typography.fontSize,
  fontWeight,
  fontFamily: fontFaces.regular,
  /** Dokunma hedefi alt sınırı (apps/mobile/AGENTS.md). */
  minTouchTarget: 44,
  scrimOpacity,
  textScale: 1,
} as const;

function scaleFontSizes(fontSizes: typeof typography.fontSize, scale: number) {
  return Object.fromEntries(
    Object.entries(fontSizes).map(([name, value]) => [name, Math.round(value * scale)]),
  ) as typeof typography.fontSize;
}

export interface AppTheme {
  scheme: ColorSchemeName;
  isDark: boolean;
  colors: SchemeColors;
  spacing: typeof theme.spacing;
  fontSize: typeof theme.fontSize;
  fontWeight: typeof theme.fontWeight;
  fontFamily: typeof theme.fontFamily;
  minTouchTarget: typeof theme.minTouchTarget;
  scrimOpacity: typeof theme.scrimOpacity;
  textScale: number;
}

const themes = Object.fromEntries(
  (Object.keys(colorSchemes) as ColorSchemeName[]).map((scheme) => [
    scheme,
    { ...theme, scheme, isDark: scheme.endsWith("-dark"), colors: colorSchemes[scheme] },
  ]),
) as Record<ColorSchemeName, AppTheme>;

/** Verilen şemanın teması (testler ve sağlayıcı dışı kullanım için). */
export function themeFor(scheme: ColorSchemeName): AppTheme {
  return themes[scheme];
}

/** Tercih ve cihaz ayarından etkin şemayı seçer. */
export function resolveScheme(
  preference: ThemePreference,
  system: string | null | undefined,
): ColorSchemeName {
  const dark = preference.mode === "dark" || (preference.mode === "system" && system === "dark");
  return `${preference.palette}-${dark ? "dark" : "light"}`;
}

// Sağlayıcı yoksa (tek ekran testleri) varsayılan açık tema kullanılır.
const ThemeContext = createContext<AppTheme>(themes["kehribar-light"]);

interface PreferenceContextValue {
  preference: ThemePreference;
  setPreference: (preference: ThemePreference) => void;
  /** Saklanan tercih okundu mu (ya da kullanıcı seçim yaptı mı). Açılışta yanlış tema görünmesin. */
  ready: boolean;
}

const PreferenceContext = createContext<PreferenceContextValue>({
  preference: DEFAULT_THEME_PREFERENCE,
  setPreference: () => undefined,
  ready: true,
});

export function useTheme(): AppTheme {
  return useContext(ThemeContext);
}

export function useThemePreference(): PreferenceContextValue {
  return useContext(PreferenceContext);
}

export interface ThemeProviderProps {
  children: ReactNode;
  /** Testler için; varsayılan cihazdaki tercih deposu. */
  store?: ThemePreferenceStore;
}

/** Kök sağlayıcı: tercihi cihazdan okur, değişince saklar ve etkin temayı dağıtır. */
export function ThemeProvider({ children, store = themePreferenceStore }: ThemeProviderProps) {
  const system = useColorScheme();
  const [preference, setPreferenceState] = useState<ThemePreference>(DEFAULT_THEME_PREFERENCE);
  // Okuma sürerken kullanıcı seçim yaptıysa okunan eski değer onu ezmesin.
  const changedRef = useRef(false);
  const [ready, setReady] = useState(false);

  useEffect(() => {
    let active = true;
    void store.load().then((saved) => {
      if (!active) return;
      if (!changedRef.current) setPreferenceState(saved);
      setReady(true);
    });
    return () => {
      active = false;
    };
  }, [store]);

  const setPreference = useCallback(
    (next: ThemePreference) => {
      changedRef.current = true;
      setPreferenceState(next);
      setReady(true);
      void store.save(next);
    },
    [store],
  );

  const scheme = resolveScheme(preference, system);
  const baseTheme = themes[scheme];
  const currentTheme = useMemo(() => {
    if (!preference.largeText) return baseTheme;
    const textScale = 1.15;
    return {
      ...baseTheme,
      fontSize: scaleFontSizes(baseTheme.fontSize, textScale),
      textScale,
    };
  }, [baseTheme, preference.largeText]);
  const preferenceValue = useMemo(
    () => ({ preference, setPreference, ready }),
    [preference, setPreference, ready],
  );

  return (
    <PreferenceContext.Provider value={preferenceValue}>
      <ThemeContext.Provider value={currentTheme}>{children}</ThemeContext.Provider>
    </PreferenceContext.Provider>
  );
}

/**
 * Temaya bağlı stil tablosu kancası üretir. Tablo her şema için bir kez oluşturulur.
 *
 * ```ts
 * const useStyles = createStyles((t) => StyleSheet.create({ title: { color: t.colors.textPrimary } }));
 * function Screen() { const styles = useStyles(); ... }
 * ```
 */
export function createStyles<T>(factory: (t: AppTheme) => T): () => T {
  const cache = new Map<string, T>();
  return function useStyles() {
    const t = useTheme();
    const cacheKey = `${t.scheme}:${t.textScale}`;
    let styles = cache.get(cacheKey);
    if (!styles) {
      styles = withAppFont(factory(t));
      cache.set(cacheKey, styles);
    }
    return styles;
  };
}

/** Henüz içeriği olmayan sekme ve giriş ekranlarının ortak düzeni. */
export const usePlaceholderStyles = createStyles((t) =>
  StyleSheet.create({
    container: {
      flex: 1,
      alignItems: "center",
      justifyContent: "center",
      padding: t.spacing[4],
      gap: t.spacing[2],
      backgroundColor: t.colors.background,
    },
    title: {
      color: t.colors.primary,
      fontSize: t.fontSize.xl,
      fontWeight: t.fontWeight.bold,
    },
    body: {
      color: t.colors.textSecondary,
      fontSize: t.fontSize.md,
      textAlign: "center",
    },
  }),
);
