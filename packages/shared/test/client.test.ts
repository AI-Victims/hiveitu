/**
 * `createApiClient` testleri (#4; ADR-0007 Consequences, ADR-0008).
 *
 * Gerçek ağ yok: `fetch` seçeneğiyle sahte bir sunucu verilir. Sahte sunucu gelen istekleri
 * kaydeder ve her istek için sıradaki yanıtı (ya da yol için tanımlı işleyiciyi) döner.
 * Token'ları uygulama saklar; istemci onlara callback'lerle erişir (#4 kararı 2).
 */
import { describe, expect, expectTypeOf, it, vi } from "vitest";

import {
  createApiClient,
  type ApiClientOptions,
  type ApiErrorResponse,
  type components,
} from "../src/index";

const BASE = "https://api.test";
const REFRESH = "/api/v1/auth/refresh";

type Seen = { method: string; path: string; authorization: string | null; body: string };

function json(status: number, body: unknown): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

function apiError(status: number, code: string, message = "Hata"): Response {
  return json(status, { error: { code, message, details: {} } });
}

function tokensOut(access: string, refresh: string): Response {
  return json(200, {
    access_token: access,
    refresh_token: refresh,
    token_type: "bearer",
    expires_in: 900,
    session_expires_at: "2026-12-12T10:00:00Z",
  });
}

/** Yol → yanıt üreticileri; her çağrıda listedeki sıradaki kullanılır. */
function fakeServer(routes: Record<string, Array<(seen: Seen) => Response | Promise<Response>>>) {
  const seen: Seen[] = [];
  const fetch = vi.fn(async (input: Request) => {
    const url = new URL(input.url);
    const entry: Seen = {
      method: input.method,
      path: url.pathname,
      authorization: input.headers.get("Authorization"),
      body: await input.text(),
    };
    seen.push(entry);
    const queue = routes[url.pathname];
    const next = queue?.shift();
    if (!next) throw new Error(`Beklenmeyen istek: ${input.method} ${url.pathname}`);
    return next(entry);
  });
  return { fetch, seen, calls: (path: string) => seen.filter((s) => s.path === path) };
}

/** Uygulamanın token deposu gibi davranan callback'ler. */
function store(access: string | null = "access-1", refresh: string | null = "refresh-1") {
  const state = { access, refresh };
  const options = {
    getAccessToken: vi.fn(() => state.access),
    getRefreshToken: vi.fn(() => state.refresh),
    setTokens: vi.fn((tokens: { accessToken: string; refreshToken: string }) => {
      state.access = tokens.accessToken;
      state.refresh = tokens.refreshToken;
    }),
    clearTokens: vi.fn(() => {
      state.access = null;
      state.refresh = null;
    }),
    onUnauthorized: vi.fn(),
  } satisfies Omit<ApiClientOptions, "baseUrl" | "fetch">;
  return { state, options };
}

function client(server: ReturnType<typeof fakeServer>, tokens: ReturnType<typeof store>) {
  return createApiClient({ baseUrl: BASE, fetch: server.fetch, ...tokens.options });
}

describe("Authorization başlığı", () => {
  it("saklanan access token'ı Bearer olarak ekler", async () => {
    const server = fakeServer({ "/api/v1/notifications": [() => json(200, { items: [] })] });
    const api = client(server, store("access-1"));

    const { response } = await api.GET("/api/v1/notifications");

    expect(response.status).toBe(200);
    expect(server.seen[0]?.authorization).toBe("Bearer access-1");
  });

  it("token yoksa başlık eklemez", async () => {
    const server = fakeServer({ "/api/v1/notifications": [() => apiError(401, "UNAUTHORIZED")] });
    const api = client(server, store(null, null));

    await api.GET("/api/v1/notifications");

    expect(server.seen[0]?.authorization).toBeNull();
  });
});

describe("401 TOKEN_EXPIRED → tek refresh ve tekrar", () => {
  it("refresh'i saklanan refresh token'la yapar, yeni token'ları yazar ve isteği tekrarlar", async () => {
    const server = fakeServer({
      "/api/v1/notifications": [
        () => apiError(401, "TOKEN_EXPIRED"),
        () => json(200, { items: [] }),
      ],
      [REFRESH]: [() => tokensOut("access-2", "refresh-2")],
    });
    const tokens = store();
    const api = client(server, tokens);

    const { response } = await api.GET("/api/v1/notifications");

    expect(response.status).toBe(200);
    expect(server.calls(REFRESH)).toHaveLength(1);
    expect(JSON.parse(server.calls(REFRESH)[0]!.body)).toEqual({ refresh_token: "refresh-1" });
    expect(tokens.options.setTokens).toHaveBeenCalledWith({
      accessToken: "access-2",
      refreshToken: "refresh-2",
    });
    expect(server.calls("/api/v1/notifications").map((s) => s.authorization)).toEqual([
      "Bearer access-1",
      "Bearer access-2",
    ]);
    expect(tokens.options.onUnauthorized).not.toHaveBeenCalled();
  });

  it("tekrarlanan istek gövdesini yeniden gönderir", async () => {
    const payload = { community_id: 1, name: "Grup", visibility: "public" };
    const server = fakeServer({
      "/api/v1/study-groups": [() => apiError(401, "TOKEN_EXPIRED"), () => json(201, {})],
      [REFRESH]: [() => tokensOut("access-2", "refresh-2")],
    });
    const api = client(server, store());

    await api.POST("/api/v1/study-groups", { body: payload as never });

    const sent = server.calls("/api/v1/study-groups").map((s) => JSON.parse(s.body));
    expect(sent).toEqual([payload, payload]);
  });

  it("tekrar da 401 dönerse bir daha refresh yapmaz (döngü yok)", async () => {
    const server = fakeServer({
      "/api/v1/notifications": [
        () => apiError(401, "TOKEN_EXPIRED"),
        () => apiError(401, "TOKEN_EXPIRED"),
      ],
      [REFRESH]: [() => tokensOut("access-2", "refresh-2")],
    });
    const api = client(server, store());

    const { response } = await api.GET("/api/v1/notifications");

    expect(response.status).toBe(401);
    expect(server.calls(REFRESH)).toHaveLength(1);
  });

  // Oturum, yenileme ile tekrar arasında kapatılmış olabilir: tekrarın yanıtı da çıkış kontrolünden geçer.
  it.each([
    [401, "SESSION_EXPIRED"],
    [403, "ACCOUNT_SUSPENDED"],
  ] as const)("tekrar %i %s dönerse çıkış yapar", async (status, code) => {
    const server = fakeServer({
      "/api/v1/notifications": [() => apiError(401, "TOKEN_EXPIRED"), () => apiError(status, code)],
      [REFRESH]: [() => tokensOut("access-2", "refresh-2")],
    });
    const tokens = store();
    const api = client(server, tokens);

    const { response } = await api.GET("/api/v1/notifications");

    expect(response.status).toBe(status);
    expect(server.calls(REFRESH)).toHaveLength(1);
    expect(tokens.options.clearTokens).toHaveBeenCalledTimes(1);
    expect(tokens.options.onUnauthorized).toHaveBeenCalledTimes(1);
    expect(tokens.options.onUnauthorized).toHaveBeenCalledWith({ status, code });
  });

  it("girişteki 401 (INVALID_CREDENTIALS) refresh ya da çıkış tetiklemez", async () => {
    const server = fakeServer({
      "/api/v1/auth/login": [() => apiError(401, "INVALID_CREDENTIALS", "E-posta adresi veya şifre hatalı.")],
    });
    const tokens = store(null, null);
    const api = client(server, tokens);

    const { error } = await api.POST("/api/v1/auth/login", {
      body: { email: "a@itu.edu.tr", password: "x", client_type: "web" } as never,
    });

    expect(error && "error" in error ? error.error.code : undefined).toBe("INVALID_CREDENTIALS");
    expect(server.calls(REFRESH)).toHaveLength(0);
    expect(tokens.options.onUnauthorized).not.toHaveBeenCalled();
  });
});

describe("eşzamanlı 401'ler", () => {
  it("aynı anda süresi dolan istekler tek bir refresh'i bekler", async () => {
    let releaseRefresh!: () => void;
    const refreshGate = new Promise<void>((resolve) => {
      releaseRefresh = resolve;
    });
    const server = fakeServer({
      "/api/v1/notifications": [
        () => apiError(401, "TOKEN_EXPIRED"),
        () => apiError(401, "TOKEN_EXPIRED"),
        () => apiError(401, "TOKEN_EXPIRED"),
        () => json(200, { items: [] }),
        () => json(200, { items: [] }),
        () => json(200, { items: [] }),
      ],
      [REFRESH]: [
        async () => {
          await refreshGate;
          return tokensOut("access-2", "refresh-2");
        },
      ],
    });
    const api = client(server, store());

    const pending = [1, 2, 3].map(() => api.GET("/api/v1/notifications"));
    await vi.waitFor(() => expect(server.calls(REFRESH)).toHaveLength(1));
    releaseRefresh();
    const results = await Promise.all(pending);

    expect(results.map((r) => r.response.status)).toEqual([200, 200, 200]);
    expect(server.calls(REFRESH)).toHaveLength(1);
    expect(server.calls("/api/v1/notifications").slice(3).map((s) => s.authorization)).toEqual([
      "Bearer access-2",
      "Bearer access-2",
      "Bearer access-2",
    ]);
  });
});

describe("401 REFRESH_TOKEN_ROTATED (ADR-0007)", () => {
  it("saklanan refresh token değiştiyse (başka sekme yeniledi) onunla bir kez daha dener", async () => {
    const tokens = store();
    const server = fakeServer({
      "/api/v1/notifications": [
        () => apiError(401, "TOKEN_EXPIRED"),
        () => json(200, { items: [] }),
      ],
      [REFRESH]: [
        () => {
          // Başka sekme bu arada yeniledi ve depoya yeni token'ları yazdı.
          tokens.state.access = "access-other";
          tokens.state.refresh = "refresh-other";
          return apiError(401, "REFRESH_TOKEN_ROTATED");
        },
        () => tokensOut("access-3", "refresh-3"),
      ],
    });
    const api = client(server, tokens);

    const { response } = await api.GET("/api/v1/notifications");

    expect(response.status).toBe(200);
    expect(server.calls(REFRESH).map((s) => JSON.parse(s.body).refresh_token)).toEqual([
      "refresh-1",
      "refresh-other",
    ]);
    expect(server.calls("/api/v1/notifications")[1]?.authorization).toBe("Bearer access-3");
    expect(tokens.options.onUnauthorized).not.toHaveBeenCalled();
  });

  it("saklanan refresh token aynıysa çıkış yapar", async () => {
    const server = fakeServer({
      "/api/v1/notifications": [() => apiError(401, "TOKEN_EXPIRED")],
      [REFRESH]: [() => apiError(401, "REFRESH_TOKEN_ROTATED")],
    });
    const tokens = store();
    const api = client(server, tokens);

    const { response } = await api.GET("/api/v1/notifications");

    expect(response.status).toBe(401);
    expect(server.calls(REFRESH)).toHaveLength(1);
    expect(tokens.options.clearTokens).toHaveBeenCalledTimes(1);
    expect(tokens.options.onUnauthorized).toHaveBeenCalledTimes(1);
    expect(tokens.options.onUnauthorized).toHaveBeenCalledWith(
      expect.objectContaining({ status: 401, code: "REFRESH_TOKEN_ROTATED" }),
    );
  });
});

describe("oturum bitti ya da hesap askıda → onUnauthorized", () => {
  type Case = [string, { request: Response; refresh?: Response }, number, string];
  it.each<Case>([
    ["istekte 401 SESSION_EXPIRED", { request: apiError(401, "SESSION_EXPIRED") }, 401, "SESSION_EXPIRED"],
    ["refresh'te 401 SESSION_EXPIRED", { request: apiError(401, "TOKEN_EXPIRED"), refresh: apiError(401, "SESSION_EXPIRED") }, 401, "SESSION_EXPIRED"],
    ["istekte 403 ACCOUNT_SUSPENDED", { request: apiError(403, "ACCOUNT_SUSPENDED") }, 403, "ACCOUNT_SUSPENDED"],
    ["refresh'te 403 ACCOUNT_SUSPENDED", { request: apiError(401, "TOKEN_EXPIRED"), refresh: apiError(403, "ACCOUNT_SUSPENDED") }, 403, "ACCOUNT_SUSPENDED"],
    // Token bozuk ya da yok: yenileme düzeltmez, doğrudan çıkış.
    ["istekte 401 INVALID_TOKEN", { request: apiError(401, "INVALID_TOKEN") }, 401, "INVALID_TOKEN"],
    ["istekte 401 UNAUTHORIZED", { request: apiError(401, "UNAUTHORIZED") }, 401, "UNAUTHORIZED"],
  ])("%s", async (_, responses, status, code) => {
    const server = fakeServer({
      "/api/v1/notifications": [() => responses.request],
      [REFRESH]: responses.refresh ? [() => responses.refresh!] : [],
    });
    const tokens = store();
    const api = client(server, tokens);

    await api.GET("/api/v1/notifications");

    expect(tokens.options.clearTokens).toHaveBeenCalledTimes(1);
    expect(tokens.options.onUnauthorized).toHaveBeenCalledTimes(1);
    expect(tokens.options.onUnauthorized).toHaveBeenCalledWith(expect.objectContaining({ status, code }));
    expect(server.calls(REFRESH)).toHaveLength(responses.refresh ? 1 : 0);
  });

  // Aynı anda giden istekler aynı çıkış yanıtını alırsa uygulama giriş ekranına bir kez döner.
  it.each([
    [401, "SESSION_EXPIRED"],
    [403, "ACCOUNT_SUSPENDED"],
  ] as const)("eşzamanlı %i %s'ler onUnauthorized'ı bir kez çağırır", async (status, code) => {
    const server = fakeServer({
      "/api/v1/notifications": [1, 2, 3].map(() => () => apiError(status, code)),
    });
    const tokens = store();
    // Gerçek depolar (SecureStore) async: silme sürerken diğer yanıtlar da gelir.
    tokens.options.clearTokens.mockImplementation(async () => {
      await new Promise((resolve) => setTimeout(resolve, 5));
      tokens.state.access = null;
      tokens.state.refresh = null;
    });
    const api = client(server, tokens);

    await Promise.all([1, 2, 3].map(() => api.GET("/api/v1/notifications")));

    expect(tokens.options.onUnauthorized).toHaveBeenCalledTimes(1);
    expect(tokens.options.clearTokens).toHaveBeenCalledTimes(1);
  });

  it("yeniden girişten sonra gelen yeni çıkış yanıtı yine onUnauthorized'ı çağırır", async () => {
    const server = fakeServer({
      "/api/v1/notifications": [
        () => apiError(401, "SESSION_EXPIRED"),
        () => apiError(401, "SESSION_EXPIRED"),
      ],
    });
    const tokens = store();
    const api = client(server, tokens);

    await api.GET("/api/v1/notifications");
    tokens.state.access = "access-new"; // Uygulama yeniden giriş yaptı.
    tokens.state.refresh = "refresh-new";
    await api.GET("/api/v1/notifications");

    expect(tokens.options.onUnauthorized).toHaveBeenCalledTimes(2);
  });

  // Oturum yokken (giriş ekranı, WebView handoff) kapanacak bir oturum da yoktur: hata yalnızca
  // çağırana döner, form onu satır içinde gösterir (#160 Cemalcan incelemesi).
  type NoSession = [string, string, number, string, (api: ReturnType<typeof client>) => Promise<{ error?: unknown }>];
  it.each<NoSession>([
    ["girişte 403 ACCOUNT_SUSPENDED", "/api/v1/auth/login", 403, "ACCOUNT_SUSPENDED", (api) =>
      api.POST("/api/v1/auth/login", { body: { email: "a@itu.edu.tr", password: "x", client_type: "web" } as never })],
    ["handoff değişiminde 403 ACCOUNT_SUSPENDED", "/api/v1/auth/handoff/exchange", 403, "ACCOUNT_SUSPENDED", (api) =>
      api.POST("/api/v1/auth/handoff/exchange", { body: { code: "x" } as never })],
    ["korumalı uçta 401 UNAUTHORIZED", "/api/v1/notifications", 401, "UNAUTHORIZED", (api) =>
      api.GET("/api/v1/notifications")],
  ])("oturum yokken %s çıkış yaptırmaz (ardışık iki istekte de)", async (_, path, status, code, call) => {
    const server = fakeServer({ [path]: [() => apiError(status, code), () => apiError(status, code)] });
    const tokens = store(null, null);
    const api = client(server, tokens);

    const first = await call(api);
    await call(api);

    expect((first.error as ApiErrorResponse | undefined)?.error.code).toBe(code);
    expect(tokens.options.clearTokens).not.toHaveBeenCalled();
    expect(tokens.options.onUnauthorized).not.toHaveBeenCalled();
    expect(server.calls(REFRESH)).toHaveLength(0);
  });

  it("yetkisi olmayan bir rolün 403 FORBIDDEN'ı çıkış yaptırmaz", async () => {
    const server = fakeServer({ "/api/v1/study-groups": [() => apiError(403, "FORBIDDEN")] });
    const tokens = store();
    const api = client(server, tokens);

    await api.POST("/api/v1/study-groups", { body: {} as never });

    expect(tokens.options.onUnauthorized).not.toHaveBeenCalled();
    expect(tokens.options.clearTokens).not.toHaveBeenCalled();
  });
});

describe("tipli hata zarfı (ADR-0008)", () => {
  it("hata yanıtı `{ error: { code, message, details } }` olarak döner", async () => {
    const server = fakeServer({
      "/api/v1/study-groups/42": [() => apiError(404, "GROUP_NOT_FOUND", "Grup bulunamadı.")],
    });
    const api = client(server, store());

    const { data, error } = await api.GET("/api/v1/study-groups/{group_id}", {
      params: { path: { group_id: 42 } },
    });

    expect(data).toBeUndefined();
    expect(error).toEqual({
      error: { code: "GROUP_NOT_FOUND", message: "Grup bulunamadı.", details: {} },
    });
    // Sözleşme 422'yi FastAPI'nin varsayılan şemasıyla tanımlıyor; backend ise 422'yi de zarfla
    // döner (`VALIDATION_ERROR`). Bu yüzden hata tipi şimdilik iki şemanın birleşimi; zarf
    // `"error" in error` ile daraltılınca `code` ve `message` tiplidir.
    expectTypeOf(error).toMatchTypeOf<
      ApiErrorResponse | components["schemas"]["HTTPValidationError"] | undefined
    >();
    if (error && "error" in error) {
      expectTypeOf(error.error.code).toEqualTypeOf<string>();
      expectTypeOf(error.error.message).toEqualTypeOf<string>();
    }
  });
});

describe("logout()", () => {
  const LOGOUT = "/api/v1/auth/logout";

  it("/auth/logout'u access token'la çağırır ve token'ları siler", async () => {
    const server = fakeServer({ [LOGOUT]: [() => new Response(null, { status: 204 })] });
    const tokens = store();
    const api = client(server, tokens);

    await api.logout();

    expect(server.calls(LOGOUT)).toHaveLength(1);
    expect(server.calls(LOGOUT)[0]?.method).toBe("POST");
    expect(server.calls(LOGOUT)[0]?.authorization).toBe("Bearer access-1");
    expect(tokens.options.clearTokens).toHaveBeenCalledTimes(1);
    expect(tokens.state).toEqual({ access: null, refresh: null });
    expect(tokens.options.onUnauthorized).not.toHaveBeenCalled();
  });

  it.each([
    ["401 TOKEN_EXPIRED", () => apiError(401, "TOKEN_EXPIRED")],
    ["401 SESSION_EXPIRED", () => apiError(401, "SESSION_EXPIRED")],
    ["500", () => apiError(500, "INTERNAL_ERROR")],
  ])("sunucu %s dönse de token'ları siler; refresh yapmaz, hata fırlatmaz", async (_, reply) => {
    const server = fakeServer({ [LOGOUT]: [reply] });
    const tokens = store();
    const api = client(server, tokens);

    await expect(api.logout()).resolves.toBeUndefined();

    expect(server.calls(REFRESH)).toHaveLength(0);
    expect(tokens.options.clearTokens).toHaveBeenCalledTimes(1);
    expect(tokens.options.onUnauthorized).not.toHaveBeenCalled();
  });

  it("ağ hatasında da token'ları siler ve hata fırlatmaz", async () => {
    const server = fakeServer({
      [LOGOUT]: [
        () => {
          throw new TypeError("Network request failed");
        },
      ],
    });
    const tokens = store();
    const api = client(server, tokens);

    await expect(api.logout()).resolves.toBeUndefined();

    expect(tokens.options.clearTokens).toHaveBeenCalledTimes(1);
  });

  // Sürmekte olan bir yenileme logout'tan sonra 401 dönerse kullanıcı zaten çıkmıştır:
  // onUnauthorized ikinci kez "oturum kapandı" demez (#160 Cemalcan incelemesi).
  it("logout sırasında biten yenilemenin 401'i onUnauthorized'ı çağırmaz", async () => {
    let finishRefresh: (response: Response) => void = () => undefined;
    const server = fakeServer({
      "/api/v1/notifications": [() => apiError(401, "TOKEN_EXPIRED")],
      [REFRESH]: [() => new Promise<Response>((resolve) => (finishRefresh = resolve))],
      [LOGOUT]: [() => new Response(null, { status: 204 })],
    });
    const tokens = store();
    const api = client(server, tokens);

    const pending = api.GET("/api/v1/notifications");
    await vi.waitFor(() => expect(server.calls(REFRESH)).toHaveLength(1));
    await api.logout();
    finishRefresh(apiError(401, "SESSION_EXPIRED"));
    const { response } = await pending;

    expect(response.status).toBe(401);
    expect(tokens.options.clearTokens).toHaveBeenCalledTimes(1);
    expect(tokens.options.onUnauthorized).not.toHaveBeenCalled();
  });

  it("token yoksa istek atmadan yalnızca siler", async () => {
    const server = fakeServer({});
    const tokens = store(null, null);
    const api = client(server, tokens);

    await api.logout();

    expect(server.seen).toHaveLength(0);
    expect(tokens.options.clearTokens).toHaveBeenCalledTimes(1);
  });
});

describe("async callback'ler (SecureStore)", () => {
  it("Promise dönen callback'lerle de çalışır", async () => {
    const server = fakeServer({
      "/api/v1/notifications": [
        () => apiError(401, "TOKEN_EXPIRED"),
        () => json(200, { items: [] }),
      ],
      [REFRESH]: [() => tokensOut("access-2", "refresh-2")],
    });
    const state = { access: "access-1", refresh: "refresh-1" };
    const api = createApiClient({
      baseUrl: BASE,
      fetch: server.fetch,
      getAccessToken: async () => state.access,
      getRefreshToken: async () => state.refresh,
      setTokens: async (t) => {
        await Promise.resolve();
        state.access = t.accessToken;
        state.refresh = t.refreshToken;
      },
      clearTokens: async () => {},
      onUnauthorized: () => {},
    });

    const { response } = await api.GET("/api/v1/notifications");

    expect(response.status).toBe(200);
    expect(server.calls("/api/v1/notifications")[1]?.authorization).toBe("Bearer access-2");
  });
});
