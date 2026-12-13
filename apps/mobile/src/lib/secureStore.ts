/**
 * Token saklamanın TEK yeri (apps/mobile/AGENTS.md): access ve refresh token yalnızca
 * `expo-secure-store`'da (iOS Keychain, Android Keystore) tutulur; AsyncStorage'a yazılmaz.
 *
 * Okumalar bellekten gelir: SecureStore her anahtar için uygulama açılışında bir kez okunur.
 * Böylece her istek native çağrı beklemez ve paylaşılan istemcinin yenilemede yaptığı
 * "saklanan token değişti mi" karşılaştırması (`@hiveitu/shared`) tutarlı değer görür.
 * Yazmalar önce belleği, sonra SecureStore'u günceller.
 */
import type { AuthTokens } from "@hiveitu/shared";
import * as SecureStore from "expo-secure-store";

// SecureStore anahtarları yalnızca harf, rakam, ".", "-" ve "_" içerebilir.
export const ACCESS_TOKEN_KEY = "hiveitu.accessToken";
export const REFRESH_TOKEN_KEY = "hiveitu.refreshToken";

export interface TokenStore {
  getAccessToken: () => Promise<string | null>;
  getRefreshToken: () => Promise<string | null>;
  /** Yeni çifti saklar; yazma başarısız olursa hata çağırana döner (bellekteki değer yine yenidir). */
  setTokens: (tokens: AuthTokens) => Promise<void>;
  clearTokens: () => Promise<void>;
}

type Cached = { accessToken: string | null; refreshToken: string | null };

export function createTokenStore(): TokenStore {
  let cache: Cached | null = null;
  let loading: Promise<void> | null = null;

  /** İlk okuma; eşzamanlı çağrılar aynı okumayı bekler. Hata olursa sonraki çağrı yeniden dener. */
  function load(): Promise<void> {
    if (cache) return Promise.resolve();
    loading ??= (async () => {
      const [accessToken, refreshToken] = await Promise.all([
        SecureStore.getItemAsync(ACCESS_TOKEN_KEY),
        SecureStore.getItemAsync(REFRESH_TOKEN_KEY),
      ]);
      // Okuma sürerken setTokens/clearTokens çalıştıysa onların değeri geçerlidir.
      cache ??= { accessToken, refreshToken };
    })().finally(() => {
      loading = null;
    });
    return loading;
  }

  return {
    async getAccessToken() {
      await load();
      return cache?.accessToken ?? null;
    },
    async getRefreshToken() {
      await load();
      return cache?.refreshToken ?? null;
    },
    async setTokens({ accessToken, refreshToken }) {
      cache = { accessToken, refreshToken };
      await Promise.all([
        SecureStore.setItemAsync(ACCESS_TOKEN_KEY, accessToken),
        SecureStore.setItemAsync(REFRESH_TOKEN_KEY, refreshToken),
      ]);
    },
    async clearTokens() {
      cache = { accessToken: null, refreshToken: null };
      await Promise.all([
        SecureStore.deleteItemAsync(ACCESS_TOKEN_KEY),
        SecureStore.deleteItemAsync(REFRESH_TOKEN_KEY),
      ]);
    },
  };
}

/** Uygulamanın tek token deposu. */
export const tokenStore = createTokenStore();
