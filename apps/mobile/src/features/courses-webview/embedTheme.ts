import type { ColorSchemeName } from "@hiveitu/tokens";

/**
 * Uygulamanın etkin temasını WebView'daki web sayfasına aktarır (#366). Web tarafı bu global
 * değişkeni okur ve olayı dinler (apps/web/src/app/themePreference.tsx: `EMBED_SCHEME_GLOBAL`,
 * `EMBED_SCHEME_EVENT`); adlar iki tarafta aynı olmalıdır. Token ya da kullanıcı verisi
 * taşımaz; yalnızca şema adı (ör. "kehribar-light" | "arduvaz-dark").
 */
export const EMBED_SCHEME_GLOBAL = "__HIVEITU_EMBED_SCHEME__";
export const EMBED_SCHEME_EVENT = "hiveitu:embed-scheme";

/** WebView'a enjekte edilen betik. Sondaki `true;` Android'de gereklidir. */
export function embedSchemeScript(scheme: ColorSchemeName): string {
  return (
    `window[${JSON.stringify(EMBED_SCHEME_GLOBAL)}]=${JSON.stringify(scheme)};` +
    `window.dispatchEvent(new Event(${JSON.stringify(EMBED_SCHEME_EVENT)}));true;`
  );
}
