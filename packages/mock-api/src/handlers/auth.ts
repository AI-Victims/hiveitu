/**
 * Sahte oturum (#44; ADR-0007 akışını taklit eder): giriş, dönen refresh token, çıkış, handoff.
 * Token'lar anlamsız dizgelerdir; erişim token'ı `POST /__mock/expire-tokens` ile süresi dolmuş sayılır.
 */
import {
  currentUser,
  MockError,
  noContent,
  ok,
  requiredEnum,
  requiredString,
  type HandlerContext,
  type HandlerMap,
  type Schemas,
} from "../http.ts";
import type { Store, StoredUser } from "../store.ts";

const ACCESS_TTL_SECONDS = 15 * 60;
const SESSION_DAYS = 30;
const HANDOFF_TTL_SECONDS = 60;

const invalidCredentials = (): MockError =>
  new MockError(401, "INVALID_CREDENTIALS", "E-posta adresi veya şifre hatalı.");

function issueTokens(store: Store, sessionId: number): Schemas["TokenOut"] {
  const session = store.sessions.get(sessionId)!;
  const access = store.token("access");
  const refresh = store.token("refresh");
  store.accessTokens.set(access, { session_id: sessionId, expired: false });
  store.refreshTokens.set(refresh, { session_id: sessionId, used: false });
  return {
    access_token: access,
    refresh_token: refresh,
    token_type: "bearer",
    expires_in: ACCESS_TTL_SECONDS,
    session_expires_at: session.expires_at,
  };
}

function openSession(store: Store, user: StoredUser): Schemas["TokenOut"] {
  const id = store.nextId();
  const expires = new Date(Date.now() + SESSION_DAYS * 24 * 3600 * 1000);
  store.sessions.set(id, {
    id,
    user_id: user.id,
    active: true,
    expires_at: expires.toISOString().replace(/\.\d{3}Z$/, "Z"),
  });
  return issueTokens(store, id);
}

/** Sunucunun korumalı uçlarda kullandığı doğrulama (ADR-0007 hata kodları). */
export function authenticate(store: Store, token: string | null): StoredUser {
  if (!token) throw new MockError(401, "UNAUTHORIZED", "Bu işlem için giriş yapmalısınız.");
  const access = store.accessTokens.get(token);
  const session = access ? store.sessions.get(access.session_id) : undefined;
  if (!access || !session) throw new MockError(401, "INVALID_TOKEN", "Erişim anahtarı geçersiz.");
  if (!session.active) throw new MockError(401, "SESSION_EXPIRED", "Oturumun süresi doldu. Tekrar giriş yapın.");
  if (access.expired) {
    throw new MockError(401, "TOKEN_EXPIRED", "Erişim anahtarının süresi doldu. Oturumu yenileyin.");
  }
  return store.users.get(session.user_id)!;
}

export function expireAccessTokens(store: Store): void {
  for (const access of store.accessTokens.values()) access.expired = true;
}

function sessionIdOf(ctx: HandlerContext): number {
  return ctx.store.accessTokens.get(ctx.req.token ?? "")!.session_id;
}

export const authHandlers: HandlerMap = {
  "POST /api/v1/auth/login": (ctx) => {
    const email = requiredString(ctx, "email", { min: 1, max: 254 }).trim().toLowerCase();
    const password = requiredString(ctx, "password", { min: 1, max: 128 });
    requiredEnum(ctx, "client", ["web", "mobile"] as const);
    if (!email.endsWith("@itu.edu.tr")) throw invalidCredentials();
    const user = [...ctx.store.users.values()].find((u) => u.email === email);
    if (!user || user.password !== password) throw invalidCredentials();
    return ok(openSession(ctx.store, user));
  },

  "POST /api/v1/auth/refresh": (ctx) => {
    const token = requiredString(ctx, "refresh_token", { min: 1, max: 200 });
    const refresh = ctx.store.refreshTokens.get(token);
    const session = refresh ? ctx.store.sessions.get(refresh.session_id) : undefined;
    if (!refresh || !session) throw new MockError(401, "INVALID_TOKEN", "Yenileme anahtarı geçersiz.");
    if (!session.active) throw new MockError(401, "SESSION_EXPIRED", "Oturumun süresi doldu. Tekrar giriş yapın.");
    if (refresh.used) {
      throw new MockError(401, "REFRESH_TOKEN_ROTATED", "Bu yenileme anahtarı zaten kullanıldı.");
    }
    refresh.used = true;
    return ok(issueTokens(ctx.store, session.id));
  },

  "POST /api/v1/auth/logout": (ctx) => {
    const sessionId = sessionIdOf(ctx);
    ctx.store.sessions.get(sessionId)!.active = false;
    for (const [token, access] of ctx.store.accessTokens) {
      if (access.session_id === sessionId) ctx.store.accessTokens.delete(token);
    }
    return noContent();
  },

  "POST /api/v1/auth/handoff": (ctx) => {
    const user = currentUser(ctx);
    const code = ctx.store.token("handoff");
    ctx.store.handoffCodes.set(code, user.id);
    const expires = new Date(Date.now() + HANDOFF_TTL_SECONDS * 1000);
    const body: Schemas["HandoffOut"] = {
      handoff_code: code,
      expires_in: HANDOFF_TTL_SECONDS,
      expires_at: expires.toISOString().replace(/\.\d{3}Z$/, "Z"),
    };
    return ok(body, 201);
  },

  "POST /api/v1/auth/handoff/exchange": (ctx) => {
    const code = requiredString(ctx, "code", { min: 1, max: 200 });
    const userId = ctx.store.handoffCodes.get(code);
    if (userId === undefined) {
      throw new MockError(401, "INVALID_HANDOFF_CODE", "Geçiş kodu geçersiz veya kullanılmış.");
    }
    ctx.store.handoffCodes.delete(code);
    return ok(openSession(ctx.store, ctx.store.users.get(userId)!));
  },

  "GET /api/v1/users/me": (ctx) => {
    const user = currentUser(ctx);
    const body: Schemas["UserOut"] = {
      id: user.id,
      email: user.email,
      full_name: user.full_name,
      roles: [...user.roles],
      email_verified: true,
    };
    return ok(body);
  },
};
