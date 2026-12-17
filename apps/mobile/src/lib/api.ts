/**
 * `@hiveitu/shared` istemcisinin mobil kurulumu (ADR-0002, ADR-0007).
 *
 * Token'lar `secureStore.ts`'ten gelir; yenileme ve oturum kapatma mantığı paylaşılan
 * istemcidedir. Oturum kapanınca (`SESSION_EXPIRED`, `ACCOUNT_SUSPENDED`, ...) token'lar
 * silinmiş olur ve `onSessionEnded` dinleyicileri çağrılır; uygulama giriş ekranına döner.
 */
import { createApiClient, type ApiClient, type UnauthorizedReason } from "@hiveitu/shared";

import { tokenStore, type TokenStore } from "./secureStore";

/** API adresi `EXPO_PUBLIC_API_URL`'den gelir (telefonda test ederken LAN IP). */
export function getApiBaseUrl(
  value: string | undefined = process.env.EXPO_PUBLIC_API_URL,
): string {
  const url = value?.trim();
  if (!url) {
    throw new Error(
      "EXPO_PUBLIC_API_URL tanımlı değil: apps/mobile/.env dosyasına API adresini yazın (ör. http://192.168.1.10:8000).",
    );
  }
  return url;
}

export interface MobileApiClientOptions {
  baseUrl: string;
  tokens: TokenStore;
  onUnauthorized: (reason: UnauthorizedReason) => void;
  /** Testler için; varsayılan global `fetch`. */
  fetch?: (request: Request) => Promise<Response>;
}

export function createMobileApiClient({
  baseUrl,
  tokens,
  onUnauthorized,
  fetch,
}: MobileApiClientOptions): ApiClient {
  return createApiClient({
    baseUrl,
    getAccessToken: () => tokens.getAccessToken(),
    getRefreshToken: () => tokens.getRefreshToken(),
    setTokens: (pair) => tokens.setTokens(pair),
    clearTokens: () => tokens.clearTokens(),
    onUnauthorized,
    fetch,
  });
}

type SessionEndedListener = (reason: UnauthorizedReason) => void;
const listeners = new Set<SessionEndedListener>();

/** Oturum sunucu tarafından kapanınca çağrılır. Dönen fonksiyon aboneliği bırakır. */
export function onSessionEnded(listener: SessionEndedListener): () => void {
  listeners.add(listener);
  return () => {
    listeners.delete(listener);
  };
}

let client: ApiClient | null = null;

/** Uygulamanın tek API istemcisi; ilk çağrıda kurulur. */
export function getApi(): ApiClient {
  client ??= createMobileApiClient({
    baseUrl: getApiBaseUrl(),
    tokens: tokenStore,
    onUnauthorized: (reason) => {
      for (const listener of [...listeners]) listener(reason);
    },
  });
  return client;
}
