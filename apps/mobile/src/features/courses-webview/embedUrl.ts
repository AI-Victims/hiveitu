/**
 * Web uygulamasının embed adresleri (ADR-0003). Access token asla URL'ye yazılmaz; yalnızca
 * 60 saniyelik, tek kullanımlık handoff kodu `/embed/handoff`'a gider.
 */

export const HANDOFF_PATH = "/embed/handoff";

/** Web adresi `EXPO_PUBLIC_WEB_URL`'den gelir (telefonda test ederken LAN IP). */
export function getWebBaseUrl(
  value: string | undefined = process.env.EXPO_PUBLIC_WEB_URL,
): string {
  const url = value?.trim();
  if (!url) {
    throw new Error(
      "EXPO_PUBLIC_WEB_URL tanımlı değil: apps/mobile/.env dosyasına web adresini yazın (ör. http://192.168.1.10:5173).",
    );
  }
  return new URL(url).origin;
}

/** Handoff karşılama sayfası: kodu web oturumuna çevirir, sonra `next`'e gider. */
export function buildHandoffUrl(webBaseUrl: string, code: string, next: string): string {
  const url = new URL(HANDOFF_PATH, webBaseUrl);
  url.searchParams.set("code", code);
  url.searchParams.set("next", next);
  return url.toString();
}

/** Oturum açıldıktan sonra bir bölüme doğrudan gitmek için. */
export function buildEmbedUrl(webBaseUrl: string, path: string): string {
  return new URL(path, webBaseUrl).toString();
}

/**
 * Dilekçe PDF'ini tarayıcıda gösteren web sayfası (#499). Kısa ömürlü PDF anahtarı `#`
 * sonrasındadır: web sunucusuna gönderilmez.
 */
export function buildPetitionPdfUrl(webBaseUrl: string, token: string): string {
  return `${buildEmbedUrl(webBaseUrl, "/embed/petitions/pdf")}#${token}`;
}

/** Açık WebView'ı bir adrese götüren betik; `source` değişmediğinde sayfayı bu açar (#472). */
export function openUrlScript(url: string): string {
  return `window.location.assign(${JSON.stringify(url)}); true;`;
}

function parse(url: string): URL | null {
  try {
    return new URL(url);
  } catch {
    return null;
  }
}

/** Adres web uygulamasının kendisinde mi? Değilse WebView'da açılmaz. */
export function isWebOrigin(webBaseUrl: string, url: string): boolean {
  return parse(url)?.origin === new URL(webBaseUrl).origin;
}

/** Web uygulamasında, embed modunun içinde mi (handoff sayfası hariç)? */
export function isEmbedPage(webBaseUrl: string, url: string): boolean {
  const parsed = parse(url);
  if (!parsed || parsed.origin !== new URL(webBaseUrl).origin) return false;
  return parsed.pathname.startsWith("/embed/") && !isHandoffPage(webBaseUrl, url);
}

export function isHandoffPage(webBaseUrl: string, url: string): boolean {
  const parsed = parse(url);
  if (!parsed || parsed.origin !== new URL(webBaseUrl).origin) return false;
  return parsed.pathname === HANDOFF_PATH || parsed.pathname.startsWith(`${HANDOFF_PATH}/`);
}
