/**
 * Görünüm tercihi (#362): koyu mod açık mı, kapalı mı, cihaz ayarını mı izliyor ve hangi
 * renk paleti (Kehribar / Adaçayı / Arduvaz / Kiremit) seçili. X'in "Görünüm" ayarına benzer.
 *
 * Tercih gizli bir bilgi değildir; uygulamada zaten kurulu olan `expo-secure-store` üzerinden
 * (`preferenceStore`) cihazda saklanır, yeni bir depolama bağımlılığı gerekmez. Okuma ya da yazma başarısız olursa
 * varsayılan kullanılır, uygulama çalışmaya devam eder.
 */
import { colorPaletteNames, type ThemePaletteName } from "@hiveitu/tokens";

import { preferenceStore } from "./secureStore";

export type ThemeMode = "system" | "light" | "dark";

export interface ThemePreference {
  /** `system`: cihazın açık/koyu ayarını izler. */
  mode: ThemeMode;
  /** Seçilen renk paleti; açık/koyu şema moda göre seçilir. */
  palette: ThemePaletteName;
  /** Uygulama içi metin ölçüsünü büyütür; eski kayıtlarda varsayılan kapalıdır. */
  largeText?: boolean;
}

export const THEME_PREFERENCE_KEY = "hiveitu.themePreference";

export const DEFAULT_THEME_PREFERENCE: ThemePreference = {
  mode: "system",
  palette: "kehribar",
};

const MODES: readonly ThemeMode[] = ["system", "light", "dark"];

/** Saklanan metni doğrular; bozuk ya da eski biçimdeki değerler varsayılana döner. */
export function parseThemePreference(raw: string | null): ThemePreference {
  if (!raw) return DEFAULT_THEME_PREFERENCE;
  try {
    const value = JSON.parse(raw) as Partial<ThemePreference>;
    const preference: ThemePreference = {
      mode: MODES.includes(value.mode as ThemeMode)
        ? (value.mode as ThemeMode)
        : DEFAULT_THEME_PREFERENCE.mode,
      palette: colorPaletteNames.includes(value.palette as ThemePaletteName)
        ? (value.palette as ThemePaletteName)
        : DEFAULT_THEME_PREFERENCE.palette,
    };
    if (typeof value.largeText === "boolean") preference.largeText = value.largeText;
    return preference;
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
