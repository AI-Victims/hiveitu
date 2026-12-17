/**
 * `src/lib/api.ts` testleri (#6): `@hiveitu/shared` istemcisinin mobil kurulumu.
 * Yenileme mantığının kendisi `packages/shared`'de test ediliyor; burada token'ların
 * SecureStore'a bağlandığı ve oturum kapanınca uygulamanın haberdar edildiği doğrulanır.
 */
import { createMobileApiClient, getApiBaseUrl } from "../api";
import { ACCESS_TOKEN_KEY, REFRESH_TOKEN_KEY, createTokenStore } from "../secureStore";

// Testteki ve izole yüklenen modüllerdeki sahte SecureStore aynı depoyu görür.
const mockItems = new Map<string, string>();
jest.mock("expo-secure-store", () => ({
  getItemAsync: jest.fn(async (key: string) => mockItems.get(key) ?? null),
  setItemAsync: jest.fn(async (key: string, value: string) => {
    mockItems.set(key, value);
  }),
  deleteItemAsync: jest.fn(async (key: string) => {
    mockItems.delete(key);
  }),
}));

const items = mockItems;

const BASE = "https://api.test";
const REFRESH = "/api/v1/auth/refresh";

type Seen = { method: string; path: string; authorization: string | null; body: string };

function json(status: number, body: unknown): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

function apiError(status: number, code: string): Response {
  return json(status, { error: { code, message: "Hata", details: {} } });
}

function tokensOut(access: string, refresh: string): Response {
  return json(200, {
    access_token: access,
    refresh_token: refresh,
    token_type: "bearer",
    expires_in: 900,
    session_expires_at: "2027-01-12T10:00:00Z",
  });
}

/** Sahte sunucu: istekleri kaydeder, her biri için işleyicinin yanıtını döner. */
function fakeServer(handler: (seen: Seen, index: number) => Response | Promise<Response>) {
  const seen: Seen[] = [];
  const fetch = jest.fn(async (request: Request) => {
    const entry: Seen = {
      method: request.method,
      path: new URL(request.url).pathname,
      authorization: request.headers.get("Authorization"),
      body: await request.text(),
    };
    seen.push(entry);
    return handler(entry, seen.length - 1);
  });
  return { seen, fetch };
}

function signIn(access = "access-1", refresh = "refresh-1") {
  items.set(ACCESS_TOKEN_KEY, access);
  items.set(REFRESH_TOKEN_KEY, refresh);
}

beforeEach(() => {
  items.clear();
  jest.clearAllMocks();
});

describe("getApiBaseUrl", () => {
  test("EXPO_PUBLIC_API_URL değerini döner", () => {
    expect(getApiBaseUrl("http://192.168.1.10:8000")).toBe("http://192.168.1.10:8000");
  });

  test.each([undefined, "", "   "])("değer yoksa (%p) adı geçen bir hata fırlatır", (value) => {
    expect(() => getApiBaseUrl(value)).toThrow("EXPO_PUBLIC_API_URL");
  });
});

describe("createMobileApiClient", () => {
  test("istek SecureStore'daki access token'ı Bearer olarak taşır", async () => {
    signIn();
    const server = fakeServer(() => json(200, { items: [] }));
    const api = createMobileApiClient({
      baseUrl: BASE,
      tokens: createTokenStore(),
      onUnauthorized: jest.fn(),
      fetch: server.fetch,
    });

    await api.GET("/api/v1/notifications/unread-count");

    expect(server.seen[0]).toMatchObject({
      method: "GET",
      path: "/api/v1/notifications/unread-count",
      authorization: "Bearer access-1",
    });
  });

  test("oturum yoksa Authorization başlığı gönderilmez", async () => {
    const server = fakeServer(() => json(200, { status: "ok" }));
    const api = createMobileApiClient({
      baseUrl: BASE,
      tokens: createTokenStore(),
      onUnauthorized: jest.fn(),
      fetch: server.fetch,
    });

    await api.GET("/api/v1/health");

    expect(server.seen[0].authorization).toBeNull();
  });

  test("TOKEN_EXPIRED: saklanan refresh token'la yeniler, yeni token'ları SecureStore'a yazar, isteği tekrarlar", async () => {
    signIn();
    const server = fakeServer((seen) => {
      if (seen.path === REFRESH) return tokensOut("access-2", "refresh-2");
      return seen.authorization === "Bearer access-2"
        ? json(200, { count: 3 })
        : apiError(401, "TOKEN_EXPIRED");
    });
    const onUnauthorized = jest.fn();
    const api = createMobileApiClient({
      baseUrl: BASE,
      tokens: createTokenStore(),
      onUnauthorized,
      fetch: server.fetch,
    });

    const { data, response } = await api.GET("/api/v1/notifications/unread-count");

    expect(response.status).toBe(200);
    expect(data).toEqual({ count: 3 });
    const refresh = server.seen.filter((s) => s.path === REFRESH);
    expect(refresh).toHaveLength(1);
    expect(JSON.parse(refresh[0].body)).toEqual({ refresh_token: "refresh-1" });
    expect(items.get(ACCESS_TOKEN_KEY)).toBe("access-2");
    expect(items.get(REFRESH_TOKEN_KEY)).toBe("refresh-2");
    expect(onUnauthorized).not.toHaveBeenCalled();
  });

  test("eşzamanlı iki TOKEN_EXPIRED tek yenileme yapar", async () => {
    signIn();
    const server = fakeServer((seen) => {
      if (seen.path === REFRESH) return tokensOut("access-2", "refresh-2");
      return seen.authorization === "Bearer access-2"
        ? json(200, { count: 0 })
        : apiError(401, "TOKEN_EXPIRED");
    });
    const api = createMobileApiClient({
      baseUrl: BASE,
      tokens: createTokenStore(),
      onUnauthorized: jest.fn(),
      fetch: server.fetch,
    });

    const [a, b] = await Promise.all([
      api.GET("/api/v1/notifications/unread-count"),
      api.GET("/api/v1/notifications/unread-count"),
    ]);

    expect(a.response.status).toBe(200);
    expect(b.response.status).toBe(200);
    expect(server.seen.filter((s) => s.path === REFRESH)).toHaveLength(1);
  });

  test("SESSION_EXPIRED: SecureStore temizlenir ve uygulamaya bir kez haber verilir", async () => {
    signIn();
    const server = fakeServer(() => apiError(401, "SESSION_EXPIRED"));
    const onUnauthorized = jest.fn();
    const tokens = createTokenStore();
    const api = createMobileApiClient({
      baseUrl: BASE,
      tokens,
      onUnauthorized,
      fetch: server.fetch,
    });

    await Promise.all([
      api.GET("/api/v1/notifications/unread-count"),
      api.GET("/api/v1/notifications"),
    ]);

    expect(items.has(ACCESS_TOKEN_KEY)).toBe(false);
    expect(items.has(REFRESH_TOKEN_KEY)).toBe(false);
    await expect(tokens.getAccessToken()).resolves.toBeNull();
    expect(onUnauthorized).toHaveBeenCalledTimes(1);
    expect(onUnauthorized).toHaveBeenCalledWith({ status: 401, code: "SESSION_EXPIRED" });
  });

  test("logout SecureStore'u temizler ve uygulamaya haber vermez", async () => {
    signIn();
    const server = fakeServer(() => new Response(null, { status: 204 }));
    const onUnauthorized = jest.fn();
    const api = createMobileApiClient({
      baseUrl: BASE,
      tokens: createTokenStore(),
      onUnauthorized,
      fetch: server.fetch,
    });

    await api.logout();

    expect(server.seen[0]).toMatchObject({ path: "/api/v1/auth/logout", authorization: "Bearer access-1" });
    expect(items.size).toBe(0);
    expect(onUnauthorized).not.toHaveBeenCalled();
  });
});

describe("getApi ve onSessionEnded", () => {
  const originalFetch = globalThis.fetch;
  const originalUrl = process.env.EXPO_PUBLIC_API_URL;

  afterEach(() => {
    globalThis.fetch = originalFetch;
    process.env.EXPO_PUBLIC_API_URL = originalUrl;
  });

  /** Modülü yeni durumla yükler: tekil istemci ve dinleyiciler testler arasında paylaşılmaz. */
  function loadApiModule(): typeof import("../api") {
    let mod!: typeof import("../api");
    jest.isolateModules(() => {
      // Jest'te dinamik import() deneysel VM modülleri ister; burada require gerekir.
      // eslint-disable-next-line @typescript-eslint/no-require-imports
      mod = require("../api");
    });
    return mod;
  }

  test("tek bir istemci döner ve EXPO_PUBLIC_API_URL'e istek atar", async () => {
    process.env.EXPO_PUBLIC_API_URL = "http://10.0.0.5:8000/";
    const server = fakeServer(() => json(200, { status: "ok" }));
    globalThis.fetch = server.fetch as unknown as typeof fetch;
    const { getApi } = loadApiModule();

    expect(getApi()).toBe(getApi());
    await getApi().GET("/api/v1/health");

    expect(server.fetch).toHaveBeenCalledTimes(1);
    const request = server.fetch.mock.calls[0][0] as Request;
    expect(request.url).toBe("http://10.0.0.5:8000/api/v1/health");
  });

  test("oturum kapanınca abone olan dinleyiciler çağrılır; aboneliği bırakan çağrılmaz", async () => {
    process.env.EXPO_PUBLIC_API_URL = BASE;
    signIn();
    const server = fakeServer(() => apiError(403, "ACCOUNT_SUSPENDED"));
    globalThis.fetch = server.fetch as unknown as typeof fetch;
    const { getApi, onSessionEnded } = loadApiModule();
    const kept = jest.fn();
    const dropped = jest.fn();
    onSessionEnded(kept);
    const unsubscribe = onSessionEnded(dropped);
    unsubscribe();

    await getApi().GET("/api/v1/notifications");

    expect(kept).toHaveBeenCalledTimes(1);
    expect(kept).toHaveBeenCalledWith({ status: 403, code: "ACCOUNT_SUSPENDED" });
    expect(dropped).not.toHaveBeenCalled();
    expect(items.size).toBe(0);
  });
});
