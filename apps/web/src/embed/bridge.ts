/**
 * Embed sayfasından mobil uygulamaya tipli mesaj (ADR-0003 madde 3). Token veya dosya içeriği
 * taşınmaz. Alan taraf: `apps/mobile/src/features/courses-webview/bridge.ts`.
 */
export type BridgeMessage = {
  /** Uygulama bu dilekçenin PDF'ini kendi oturumuyla indirip paylaşım penceresini açar (FR-16). */
  type: "petition-pdf";
  petitionId: number;
};

type AppWindow = { ReactNativeWebView?: { postMessage: (data: string) => void } };

/** Sayfa mobil uygulamanın WebView'ında mı açık? */
export function isInApp(): boolean {
  return Boolean((globalThis as AppWindow).ReactNativeWebView);
}

/** Mesajı uygulamaya iletir. Uygulamanın içinde değilsek (tarayıcı) `false` döner. */
export function postToApp(message: BridgeMessage): boolean {
  const app = (globalThis as AppWindow).ReactNativeWebView;
  if (!app) return false;
  app.postMessage(JSON.stringify(message));
  return true;
}
