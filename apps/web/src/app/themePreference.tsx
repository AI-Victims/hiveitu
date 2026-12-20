import { CssBaseline, ThemeProvider, useMediaQuery } from "@mui/material";
import { colorSchemeNames, type ColorSchemeName } from "@hiveitu/tokens";
import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from "react";

import { createAppTheme } from "./theme";

/**
 * Görünüm tercihi (#363), mobildekiyle aynı: koyu mod kapalı / açık / cihaz ayarını izle ve
 * koyu modda hangi tema (lacivert ya da siyah). Tarayıcıda `localStorage`'da saklanır.
 */
export type ThemeMode = "system" | "light" | "dark";
export type DarkVariant = "dim" | "dark";

export interface ThemePreference {
  mode: ThemeMode;
  darkVariant: DarkVariant;
}

export const THEME_PREFERENCE_KEY = "hiveitu.themePreference";
export const DEFAULT_THEME_PREFERENCE: ThemePreference = { mode: "system", darkVariant: "dim" };

const MODES: readonly ThemeMode[] = ["system", "light", "dark"];
const VARIANTS: readonly DarkVariant[] = ["dim", "dark"];

export function parseThemePreference(raw: string | null): ThemePreference {
  if (!raw) return DEFAULT_THEME_PREFERENCE;
  try {
    const value = JSON.parse(raw) as Partial<ThemePreference>;
    return {
      mode: MODES.includes(value.mode as ThemeMode)
        ? (value.mode as ThemeMode)
        : DEFAULT_THEME_PREFERENCE.mode,
      darkVariant: VARIANTS.includes(value.darkVariant as DarkVariant)
        ? (value.darkVariant as DarkVariant)
        : DEFAULT_THEME_PREFERENCE.darkVariant,
    };
  } catch {
    return DEFAULT_THEME_PREFERENCE;
  }
}

export function resolveScheme(preference: ThemePreference, systemDark: boolean): ColorSchemeName {
  const dark = preference.mode === "dark" || (preference.mode === "system" && systemDark);
  return dark ? preference.darkVariant : "light";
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

export function readEmbedScheme(): ColorSchemeName | null {
  const value = (window as unknown as Record<string, unknown>)[EMBED_SCHEME_GLOBAL];
  return (colorSchemeNames as readonly unknown[]).includes(value)
    ? (value as ColorSchemeName)
    : null;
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

interface PreferenceContextValue {
  preference: ThemePreference;
  setPreference: (preference: ThemePreference) => void;
  scheme: ColorSchemeName;
}

const PreferenceContext = createContext<PreferenceContextValue>({
  preference: DEFAULT_THEME_PREFERENCE,
  setPreference: () => undefined,
  scheme: "light",
});

export function useThemePreference(): PreferenceContextValue {
  return useContext(PreferenceContext);
}

/** Tercihi okuyup etkin şemanın MUI temasını uygular; tarayıcının kontrollerini de boyar. */
export function AppThemeProvider({ children }: { children: ReactNode }) {
  const systemDark = useMediaQuery("(prefers-color-scheme: dark)", { noSsr: true });
  const [preference, setPreferenceState] = useState<ThemePreference>(loadPreference);
  const [embedScheme, setEmbedScheme] = useState<ColorSchemeName | null>(readEmbedScheme);

  const setPreference = useCallback((next: ThemePreference) => {
    setPreferenceState(next);
    savePreference(next);
  }, []);

  // Başka sekmede değişirse bu sekme de uysun.
  useEffect(() => {
    const onStorage = (event: StorageEvent) => {
      if (event.key === THEME_PREFERENCE_KEY) setPreferenceState(parseThemePreference(event.newValue));
    };
    window.addEventListener("storage", onStorage);
    return () => window.removeEventListener("storage", onStorage);
  }, []);

  // Mobil uygulama temayı değiştirince WebView'daki sayfa da hemen uysun.
  useEffect(() => {
    const onEmbedScheme = () => setEmbedScheme(readEmbedScheme());
    window.addEventListener(EMBED_SCHEME_EVENT, onEmbedScheme);
    return () => window.removeEventListener(EMBED_SCHEME_EVENT, onEmbedScheme);
  }, []);

  const scheme = embedScheme ?? resolveScheme(preference, systemDark);
  const theme = useMemo(() => createAppTheme(scheme), [scheme]);
  const value = useMemo(
    () => ({ preference, setPreference, scheme }),
    [preference, setPreference, scheme],
  );

  return (
    <PreferenceContext.Provider value={value}>
      <ThemeProvider theme={theme}>
        <CssBaseline enableColorScheme />
        {children}
      </ThemeProvider>
    </PreferenceContext.Provider>
  );
}
