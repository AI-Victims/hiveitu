/**
 * Token saklamanın TEK yeri (apps/mobile/AGENTS.md): access ve refresh token yalnızca
 * `expo-secure-store`'da (iOS Keychain, Android Keystore) tutulur; AsyncStorage'a yazılmaz.
 *
 * Okumalar bellekten gelir: SecureStore her anahtar için uygulama açılışında bir kez okunur.
 * Böylece her istek native çağrı beklemez ve paylaşılan istemcinin yenilemede yaptığı
 * "saklanan token değişti mi" karşılaştırması (`@hiveitu/shared`) tutarlı değer görür.
 * Yazma ve silmeler tek bir sırada çalışır (yenileme ile çıkış yarışamaz); yazma
 * başarısız olursa bellek ve depo temizlenir, böylece yarım kalmış bir çift kullanılmaz.
 */
import type { AuthTokens } from "@hiveitu/shared";
import * as SecureStore from "expo-secure-store";

// SecureStore anahtarları yalnızca harf, rakam, ".", "-" ve "_" içerebilir.
export const ACCESS_TOKEN_KEY = "hiveitu.accessToken";
export const REFRESH_TOKEN_KEY = "hiveitu.refreshToken";

/** Token'lar iCloud/cihaz yedeğiyle başka cihaza taşınmaz. */
const KEYCHAIN_OPTIONS = { keychainAccessible: SecureStore.WHEN_UNLOCKED_THIS_DEVICE_ONLY };

export interface TokenStore {
  getAccessToken: () => Promise<string | null>;
  getRefreshToken: () => Promise<string | null>;
  /** Yeni çifti saklar; yazma başarısız olursa depo temizlenir ve hata çağırana döner. */
  setTokens: (tokens: AuthTokens) => Promise<void>;
  clearTokens: () => Promise<void>;
}

type Cached = { accessToken: string | null; refreshToken: string | null };

export function createTokenStore(): TokenStore {
  let cache: Cached | null = null;
  let loading: Promise<void> | null = null;
  let queue: Promise<unknown> = Promise.resolve();

  /** Native yazma/silmeleri çağrı sırasıyla çalıştırır; bir işlemin hatası sıradakini durdurmaz. */
  function enqueue(task: () => Promise<void>): Promise<void> {
    const run = queue.then(task, task);
    queue = run.catch(() => undefined);
    return run;
  }

  function deleteBoth() {
    return Promise.all([
      SecureStore.deleteItemAsync(ACCESS_TOKEN_KEY),
      SecureStore.deleteItemAsync(REFRESH_TOKEN_KEY),
    ]);
  }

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
    setTokens({ accessToken, refreshToken }) {
      cache = { accessToken, refreshToken };
      return enqueue(async () => {
        try {
          await Promise.all([
            SecureStore.setItemAsync(ACCESS_TOKEN_KEY, accessToken, KEYCHAIN_OPTIONS),
            SecureStore.setItemAsync(REFRESH_TOKEN_KEY, refreshToken, KEYCHAIN_OPTIONS),
          ]);
        } catch (error) {
          cache = { accessToken: null, refreshToken: null };
          await deleteBoth().catch(() => undefined);
          throw error;
        }
      });
    },
    clearTokens() {
      cache = { accessToken: null, refreshToken: null };
      return enqueue(async () => {
        await deleteBoth();
      });
    },
  };
}

/** Uygulamanın tek token deposu. */
export const tokenStore = createTokenStore();

/**
 * Gizli olmayan küçük kullanıcı tercihleri (ör. görünüm, #362). Uygulamada başka bir kalıcı
 * depo yok; SecureStore erişimi tek dosyada kalsın diye buradan verilir. Token anahtarlarına
 * yazılamaz.
 */
export const preferenceStore = {
  get(key: string): Promise<string | null> {
    assertPreferenceKey(key);
    return SecureStore.getItemAsync(key);
  },
  set(key: string, value: string): Promise<void> {
    assertPreferenceKey(key);
    return SecureStore.setItemAsync(key, value);
  },
};

function assertPreferenceKey(key: string) {
  if (key === ACCESS_TOKEN_KEY || key === REFRESH_TOKEN_KEY) {
    throw new Error("Token anahtarları tercih olarak okunamaz/yazılamaz.");
  }
}
