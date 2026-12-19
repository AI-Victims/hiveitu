/**
 * Görünüm tercihi (#362): koyu mod açık mı, kapalı mı, cihaz ayarını mı izliyor; koyu modda
 * hangi koyu tema (lacivert ya da siyah) kullanılıyor. X'in "Görünüm" ayarına benzer.
 *
 * Tercih gizli bir bilgi değildir; uygulamada zaten kurulu olan `expo-secure-store` üzerinden
 * (`preferenceStore`) cihazda saklanır, yeni bir depolama bağımlılığı gerekmez. Okuma ya da yazma başarısız olursa
 * varsayılan kullanılır, uygulama çalışmaya devam eder.
 */
import { preferenceStore } from "./secureStore";

export type ThemeMode = "system" | "light" | "dark";
export type DarkVariant = "dim" | "dark";

export interface ThemePreference {
  /** `system`: cihazın açık/koyu ayarını izler. */
  mode: ThemeMode;
  /** Koyu modda kullanılacak tema: `dim` lacivert, `dark` tam siyah. */
  darkVariant: DarkVariant;
}

export const THEME_PREFERENCE_KEY = "hiveitu.themePreference";

export const DEFAULT_THEME_PREFERENCE: ThemePreference = { mode: "system", darkVariant: "dim" };

const MODES: readonly ThemeMode[] = ["system", "light", "dark"];
const VARIANTS: readonly DarkVariant[] = ["dim", "dark"];

/** Saklanan metni doğrular; bozuk ya da eski biçimdeki değerler varsayılana döner. */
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

export interface ThemePreferenceStore {
  load: () => Promise<ThemePreference>;
  save: (preference: ThemePreference) => Promise<void>;
}

export const themePreferenceStore: ThemePreferenceStore = {
  async load() {
    try {
      return parseThemePreference(await preferenceStore.get(THEME_PREFERENCE_KEY));
    } catch {
      return DEFAULT_THEME_PREFERENCE;
    }
  },
  async save(preference) {
    try {
      await preferenceStore.set(THEME_PREFERENCE_KEY, JSON.stringify(preference));
    } catch {
      // Kaydedilemezse tercih yalnızca bu oturumda geçerli kalır.
    }
  },
};
