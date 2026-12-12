/**
 * Web ve mobilin ortak, tipli API istemcisi (#4; ADR-0002, ADR-0007, ADR-0008).
 *
 * `openapi-fetch` üretilen `paths` tipiyle istekleri tipler. Kimlik doğrulama, ona verilen
 * `fetch` sarmalayıcısında: tekrar edilecek isteğin gövdesi göndermeden önce kopyalanabilsin diye
 * middleware'de değil. Token'ları uygulama saklar (web: bellek/storage, mobil: SecureStore);
 * istemci onlara callback'lerle erişir. Burada DOM'a ya da React Native'e özgü bir API yok,
 * yalnızca global `fetch`, `Request` ve `Response` kullanılıyor.
 */
import createClient, { type Client } from "openapi-fetch";

import type { components, paths } from "../generated/api";

/** Hata zarfı (ADR-0008): `message` gösterilir, `code`'a göre dallanılır. */
export type ApiErrorResponse = components["schemas"]["ErrorResponse"];

type MaybePromise<T> = T | Promise<T>;

export interface AuthTokens {
  accessToken: string;
  refreshToken: string;
}

/** Oturumun neden kapandığı; `code` sunucunun hata kodu (ör. `SESSION_EXPIRED`). */
export interface UnauthorizedReason {
  status: 401 | 403;
  code: string;
}

export interface ApiClientOptions {
  /** Ör. `https://api.example.com` (sonunda `/` olmadan da olur). */
  baseUrl: string;
  getAccessToken: () => MaybePromise<string | null>;
  getRefreshToken: () => MaybePromise<string | null>;
  /** Yenilemeden sonra yeni token'lar (ikisi birden; refresh token her yenilemede değişir). */
  setTokens: (tokens: AuthTokens) => MaybePromise<void>;
  clearTokens: () => MaybePromise<void>;
  /**
   * Oturum kapandı: token'lar `clearTokens` ile zaten silindi; uygulama giriş ekranına döner.
   * Aynı oturum için bir kez çağrılır (eşzamanlı çıkış yanıtları tek çağrıya iner). Oturum
   * yokken (ör. girişte `403 ACCOUNT_SUSPENDED`) ve `logout()`'tan sonra çağrılmaz: hata
   * yalnızca isteği yapana döner.
   */
  onUnauthorized: (reason: UnauthorizedReason) => void;
  /** Testler ve özel durumlar için; varsayılan global `fetch`. */
  fetch?: (request: Request) => Promise<Response>;
}

export type ApiClient = Client<paths> & {
  /**
   * Oturumu kapatır: `/auth/logout`'u mevcut access token'la bir kez çağırır (yenileme denemez)
   * ve sonuç ne olursa olsun token'ları siler. Hata fırlatmaz; `onUnauthorized` çağrılmaz.
   */
  logout: () => Promise<void>;
};

const REFRESH_PATH = "/api/v1/auth/refresh";
const LOGOUT_PATH = "/api/v1/auth/logout";

/** Yenilemeyle düzelmeyen 401'ler: oturum kapanır (ADR-0007). */
const SIGN_OUT_ON_401 = new Set(["SESSION_EXPIRED", "INVALID_TOKEN", "UNAUTHORIZED"]);

type RefreshResult = { ok: true; accessToken: string } | { ok: false };

async function errorCode(response: Response): Promise<string | null> {
  try {
    const body: unknown = await response.clone().json();
    const code = (body as { error?: { code?: unknown } } | null)?.error?.code;
    return typeof code === "string" ? code : null;
  } catch {
    return null;
  }
}

function withAuth(request: Request, token: string | null): Request {
  const authed = new Request(request);
  if (token) authed.headers.set("Authorization", `Bearer ${token}`);
  return authed;
}

export function createApiClient(options: ApiClientOptions): ApiClient {
  const baseFetch = options.fetch ?? ((request: Request) => globalThis.fetch(request));
  const baseUrl = options.baseUrl.replace(/\/+$/, "");

  // Aynı anda gelen çıkış yanıtları tek çıkışı bekler: `onUnauthorized` bir kez çağrılır.
  let signingOut: Promise<void> | null = null;
  function signOut(reason: UnauthorizedReason): Promise<void> {
    signingOut ??= (async () => {
      await options.clearTokens();
      options.onUnauthorized(reason);
    })().finally(() => {
      signingOut = null;
    });
    return signingOut;
  }

  async function postRefresh(refreshToken: string): Promise<Response> {
    return baseFetch(
      new Request(baseUrl + REFRESH_PATH, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ refresh_token: refreshToken }),
      }),
    );
  }

  /** Tek yenileme. Oturum kapanacaksa burada, bir kez kapatılır. */
  async function refresh(): Promise<RefreshResult> {
    let token = await options.getRefreshToken();
    if (!token) {
      await signOut({ status: 401, code: "UNAUTHORIZED" });
      return { ok: false };
    }
    for (let attempt = 0; attempt < 2; attempt++) {
      let response: Response;
      try {
        response = await postRefresh(token);
      } catch {
        return { ok: false }; // Ağ hatası: oturum kapanmaz, istek olduğu gibi döner.
      }
      if (response.ok) {
        const body = (await response.json()) as components["schemas"]["TokenOut"];
        await options.setTokens({
          accessToken: body.access_token,
          refreshToken: body.refresh_token,
        });
        return { ok: true, accessToken: body.access_token };
      }
      if (response.status !== 401 && response.status !== 403) return { ok: false };
      const code = (await errorCode(response)) ?? "UNAUTHORIZED";
      if (code === "REFRESH_TOKEN_ROTATED" && attempt === 0) {
        // Başka bir sekme/istek yeniledi: saklanan token değiştiyse onunla bir kez daha dene.
        const stored = await options.getRefreshToken();
        if (stored && stored !== token) {
          token = stored;
          continue;
        }
      }
      // Bu arada logout() ya da yeniden giriş olduysa kapanacak oturum bu değil.
      if ((await options.getRefreshToken()) === token) {
        await signOut({ status: response.status, code });
      }
      return { ok: false };
    }
    return { ok: false };
  }

  // Oturum başına tek uçuşta yenileme: aynı anda gelen 401'ler aynı sonucu bekler (ADR-0007).
  let inFlight: Promise<RefreshResult> | null = null;
  function refreshOnce(): Promise<RefreshResult> {
    inFlight ??= refresh().finally(() => {
      inFlight = null;
    });
    return inFlight;
  }

  /** Yanıt oturumun bittiğini söylüyorsa çıkış yapar (ADR-0007). */
  async function signOutIfEnded(response: Response, usedToken: string | null): Promise<void> {
    if (response.status !== 401 && response.status !== 403) return;
    const code = await errorCode(response);
    const ended =
      (response.status === 401 && code !== null && SIGN_OUT_ON_401.has(code)) ||
      (response.status === 403 && code === "ACCOUNT_SUSPENDED");
    // Oturum yoksa (giriş, handoff) kapanacak bir şey de yok: hata yalnızca çağırana döner.
    if (!ended || usedToken === null) return;
    // Bu token'ın oturumu zaten kapatıldıysa (eşzamanlı bir istek ya da yeniden giriş) tekrar çıkış yok.
    if ((await options.getAccessToken()) !== usedToken) return;
    await signOut({ status: response.status, code: code as string });
  }

  async function authFetch(request: Request): Promise<Response> {
    const retry = request.clone();
    const usedToken = await options.getAccessToken();
    const response = await baseFetch(withAuth(request, usedToken));
    if (response.status !== 401 && response.status !== 403) return response;

    const code = await errorCode(response);
    if (response.status === 401 && code === "TOKEN_EXPIRED") {
      // Bu istek beklerken başka biri yenilediyse yeni token'la doğrudan tekrarla.
      const current = inFlight ? null : await options.getAccessToken();
      const result: RefreshResult =
        current && current !== usedToken ? { ok: true, accessToken: current } : await refreshOnce();
      if (!result.ok) return response;
      // Tekrar yenileme yapmaz (döngü yok), ama oturum bu arada kapandıysa çıkış yapar.
      const retried = await baseFetch(withAuth(retry, result.accessToken));
      await signOutIfEnded(retried, result.accessToken);
      return retried;
    }
    await signOutIfEnded(response, usedToken);
    return response;
  }

  async function logout(): Promise<void> {
    try {
      const token = await options.getAccessToken();
      if (token) {
        await baseFetch(
          new Request(baseUrl + LOGOUT_PATH, {
            method: "POST",
            headers: { Authorization: `Bearer ${token}` },
          }),
        );
      }
    } catch {
      // Ağ hatası: token'lar yine de silinir.
    } finally {
      await options.clearTokens();
    }
  }

  const client = createClient<paths>({ baseUrl, fetch: authFetch });
  return Object.assign(client, { logout });
}
