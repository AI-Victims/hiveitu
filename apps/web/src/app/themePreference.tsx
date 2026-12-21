import { CssBaseline, ThemeProvider, useMediaQuery } from "@mui/material";
import {
  colorPaletteNames,
  colorSchemeNames,
  colorSchemes,
  type ColorSchemeName,
  type ThemePaletteName,
} from "@hiveitu/tokens";
import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useLayoutEffect,
  useMemo,
  useState,
  type ReactNode,
} from "react";

import { createAppTheme } from "./theme";

/**
 * Görünüm tercihi: Koyu/Açık anahtarı ve `colorPalettes` içindeki 12 tema paleti.
 * Seçim tarayıcıda `localStorage`'da saklanır; görünüm seçicisinde yalnızca dört palet gösterilir.
 * Kullanıcı isteğiyle mod seçimi switch'tir; `system` saklanan eski tercihler için desteklenir,
 * ancak yeni seçim kontrolünde ayrıca sunulmaz.
 */

export type ThemeMode = "system" | "light" | "dark";

export interface ThemePreference {
  mode: ThemeMode;
  palette: ThemePaletteName;
}

export const THEME_PREFERENCE_KEY = "hiveitu.themePreference";
export const LARGE_TEXT_KEY = "hiveitu.largeText";
export const DEFAULT_THEME_PREFERENCE: ThemePreference = {
  mode: "system",
  palette: "kehribar",
};

const MODES: readonly ThemeMode[] = ["system", "light", "dark"];

export function parseThemePreference(raw: string | null): ThemePreference {
  if (!raw) return DEFAULT_THEME_PREFERENCE;
  try {
    const value = JSON.parse(raw) as Partial<ThemePreference>;
    return {
      mode: MODES.includes(value.mode as ThemeMode)
        ? (value.mode as ThemeMode)
        : DEFAULT_THEME_PREFERENCE.mode,
      palette: colorPaletteNames.includes(value.palette as ThemePaletteName)
        ? (value.palette as ThemePaletteName)
        : DEFAULT_THEME_PREFERENCE.palette,
    };
  } catch {
    return DEFAULT_THEME_PREFERENCE;
  }
}

export function resolveScheme(preference: ThemePreference, systemDark: boolean): ColorSchemeName {
  const dark = preference.mode === "dark" || (preference.mode === "system" && systemDark);
  return `${preference.palette}-${dark ? "dark" : "light"}`;
}

/** Etkin şemanın renklerini merkezi CSS değişkenlerine yazar; index.html bootstrap'ı da aynı adları kullanır. */
export function applyThemeCssVariables(
  scheme: ColorSchemeName,
  root: HTMLElement = document.documentElement,
): void {
  const c = colorSchemes[scheme];
  root.style.setProperty("--hive-background", c.background);
  root.style.setProperty("--hive-surface", c.surface);
  root.style.setProperty("--hive-surface-elevated", c.surfaceElevated);
  root.style.setProperty("--hive-text-primary", c.textPrimary);
  root.style.setProperty("--hive-text-secondary", c.textSecondary);
  root.style.setProperty("--hive-border", c.border);
  root.style.setProperty("--hive-accent", c.primary);
  root.style.setProperty("--hive-scrim", c.scrim);
  root.style.setProperty("--hive-success-soft-bg", c.successSoftBg);
  root.style.setProperty("--hive-success-soft-text", c.successSoftText);
  root.style.setProperty("--hive-neutral-soft-bg", c.neutralSoftBg);
  root.style.setProperty("--hive-neutral-soft-text", c.neutralSoftText);
  root.style.setProperty("--hive-shadow", c.shadow);
  root.style.backgroundColor = c.background;
  root.style.color = c.textPrimary;
  root.style.colorScheme = scheme.endsWith("-dark") ? "dark" : "light";
  root.dataset.theme = scheme;
  root.dataset.themeMode = scheme.endsWith("-dark") ? "dark" : "light";
}

/**
 * Mobil uygulamanın WebView'u (Dersler sekmesi, #366) kendi etkin temasını sayfa yüklenmeden
 * önce ve yüklendikten sonra bu global değişkene yazar, değiştiğinde olayı tetikler. Değeri
 * yalnızca o WebView yazar; normal tarayıcıda tanımsızdır. Değer varsa sayfa, kullanıcının
 * web tercihini değil uygulamanın temasını kullanır; böylece koyu uygulama içinde açık sayfa
 * açılmaz. Adlar mobildeki `features/courses-webview/embedTheme.ts` ile aynı olmalıdır.
 */
export const EMBED_SCHEME_GLOBAL = "__HIVEITU_EMBED_SCHEME__";
export const EMBED_SCHEME_EVENT = "hiveitu:embed-scheme";

const LEGACY_EMBED_SCHEMES: Record<string, ColorSchemeName> = {
  light: "kehribar-light",
  dark: "kehribar-dark",
  dim: "arduvaz-dark",
};

export function readEmbedScheme(): ColorSchemeName | null {
  const value = (window as unknown as Record<string, unknown>)[EMBED_SCHEME_GLOBAL];
  if ((colorSchemeNames as readonly unknown[]).includes(value)) {
    return value as ColorSchemeName;
  }
  return typeof value === "string" ? (LEGACY_EMBED_SCHEMES[value] ?? null) : null;
}

function loadPreference(): ThemePreference {
  try {
    return parseThemePreference(window.localStorage.getItem(THEME_PREFERENCE_KEY));
  } catch {
    return DEFAULT_THEME_PREFERENCE;
  }
}

function savePreference(preference: ThemePreference) {
  try {
    window.localStorage.setItem(THEME_PREFERENCE_KEY, JSON.stringify(preference));
  } catch {
    // Saklanamazsa (ör. gizli pencere kotası) tercih yalnızca bu sekmede geçerli kalır.
  }
}

function loadLargeText(): boolean {
  try {
    return window.localStorage.getItem(LARGE_TEXT_KEY) === "true";
  } catch {
    return false;
  }
}

function saveLargeText(value: boolean) {
  try {
    window.localStorage.setItem(LARGE_TEXT_KEY, String(value));
  } catch {
    // Saklanamazsa tercih yalnızca bu sekmede geçerli kalır.
  }
}

interface PreferenceContextValue {
  preference: ThemePreference;
  setPreference: (preference: ThemePreference) => void;
  scheme: ColorSchemeName;
  largeText: boolean;
  setLargeText: (value: boolean) => void;
}

const PreferenceContext = createContext<PreferenceContextValue>({
  preference: DEFAULT_THEME_PREFERENCE,
  setPreference: () => undefined,
  scheme: "kehribar-light",
  largeText: false,
  setLargeText: () => undefined,
});

export function useThemePreference(): PreferenceContextValue {
  return useContext(PreferenceContext);
}

/** Tercihi okuyup etkin şemanın MUI temasını uygular; tarayıcının kontrollerini de boyar. */
export function AppThemeProvider({ children }: { children: ReactNode }) {
  const systemDark = useMediaQuery("(prefers-color-scheme: dark)", { noSsr: true });
  const [preference, setPreferenceState] = useState<ThemePreference>(loadPreference);
  const [embedScheme, setEmbedScheme] = useState<ColorSchemeName | null>(readEmbedScheme);
  const [largeText, setLargeTextState] = useState(loadLargeText);

  const setPreference = useCallback((next: ThemePreference) => {
    setPreferenceState(next);
    savePreference(next);
  }, []);

  const setLargeText = useCallback((next: boolean) => {
    setLargeTextState(next);
    saveLargeText(next);
  }, []);

  // Başka sekmede değişirse bu sekme de uysun.
  useEffect(() => {
    const onStorage = (event: StorageEvent) => {
      if (event.key === THEME_PREFERENCE_KEY) setPreferenceState(parseThemePreference(event.newValue));
      if (event.key === LARGE_TEXT_KEY) setLargeTextState(event.newValue === "true");
    };
    window.addEventListener("storage", onStorage);
    return () => window.removeEventListener("storage", onStorage);
  }, []);

  // Yazı boyutu tercihi kök ölçeği büyütür; tüm rem tabanlı tipografi birlikte okunur hale gelir.
  useLayoutEffect(() => {
    document.documentElement.style.fontSize = largeText ? "112.5%" : "";
    document.documentElement.dataset.textSize = largeText ? "large" : "normal";
  }, [largeText]);

  // Mobil uygulama temayı değiştirince WebView'daki sayfa da hemen uysun.
  useEffect(() => {
    const onEmbedScheme = () => setEmbedScheme(readEmbedScheme());
    window.addEventListener(EMBED_SCHEME_EVENT, onEmbedScheme);
    return () => window.removeEventListener(EMBED_SCHEME_EVENT, onEmbedScheme);
  }, []);

  const scheme = embedScheme ?? resolveScheme(preference, systemDark);
  const theme = useMemo(() => createAppTheme(scheme), [scheme]);
  const value = useMemo(
    () => ({ preference, setPreference, scheme, largeText, setLargeText }),
    [preference, setPreference, scheme, largeText, setLargeText],
  );

  // React boyamadan önce HTML bootstrap'ının açtığı CSS değişkenlerini tam paletle eşitle.
  useLayoutEffect(() => {
    applyThemeCssVariables(scheme);
  }, [scheme]);

  return (
    <PreferenceContext.Provider value={value}>
      <ThemeProvider theme={theme}>
        <CssBaseline enableColorScheme />
        {children}
      </ThemeProvider>
    </PreferenceContext.Provider>
  );
}
