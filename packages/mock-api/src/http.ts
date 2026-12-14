/**
 * Handler'ların ortak tipleri ve yardımcıları: hata zarfı (ADR-0008), sayfalama, gövde doğrulama.
 * Yanıt tipleri `@hiveitu/shared`'ın üretilen şemalarından gelir: sözleşme değişince typecheck kırılır.
 */
import type { components } from "@hiveitu/shared";

import type { Store, StoredUser } from "./store.ts";

export type Schemas = components["schemas"];

export interface MockRequest {
  method: string;
  /** Sözleşmedeki yol şablonu, ör. `/api/v1/courses/{course_id}`. */
  template: string;
  params: Record<string, string>;
  query: URLSearchParams;
  body: unknown;
  token: string | null;
}

export interface HandlerContext {
  req: MockRequest;
  store: Store;
  /** Korumalı uçta giriş yapmış kullanıcı; açık uçta `null`. */
  user: StoredUser | null;
}

export interface HandlerResult {
  status: number;
  body?: unknown;
}

export type Handler = (ctx: HandlerContext) => HandlerResult;

/** Anahtar: `"<METOT> <sözleşmedeki yol>"`, ör. `"GET /api/v1/courses"`. */
export type HandlerMap = Record<string, Handler>;

/** Fırlatılınca sunucu ADR-0008 zarfıyla yanıtlar. */
export class MockError extends Error {
  readonly status: number;
  readonly code: string;

  constructor(status: number, code: string, message: string) {
    super(message);
    this.status = status;
    this.code = code;
  }
}

export function errorBody(code: string, message: string): Schemas["ErrorResponse"] {
  return { error: { code, message, details: {} } };
}

export const notFound = (code = "NOT_FOUND", message = "Kayıt bulunamadı."): MockError =>
  new MockError(404, code, message);

export const forbidden = (code = "FORBIDDEN", message = "Bu işlem için yetkiniz yok."): MockError =>
  new MockError(403, code, message);

export const invalid = (message = "Gönderilen veriler geçersiz."): MockError =>
  new MockError(422, "VALIDATION_ERROR", message);

export const ok = (body: unknown, status = 200): HandlerResult => ({ status, body });

export const noContent = (): HandlerResult => ({ status: 204 });

/** Korumalı uçlarda sunucu kullanıcıyı doğrulamıştır; handler'lar bunu kullanır. */
export function currentUser(ctx: HandlerContext): StoredUser {
  if (!ctx.user) throw new MockError(401, "UNAUTHORIZED", "Bu işlem için giriş yapmalısınız.");
  return ctx.user;
}

export function intParam(ctx: HandlerContext, name: string): number {
  const raw = ctx.req.params[name] ?? "";
  if (!/^\d+$/.test(raw)) throw invalid(`'${name}' bir tam sayı olmalı.`);
  return Number(raw);
}

export function optionalIntQuery(ctx: HandlerContext, name: string): number | null {
  const raw = ctx.req.query.get(name);
  if (raw === null || raw === "") return null;
  if (!/^\d+$/.test(raw)) throw invalid(`'${name}' bir tam sayı olmalı.`);
  return Number(raw);
}

export const DEFAULT_LIMIT = 20;
export const MAX_LIMIT = 100;

/**
 * Basit sayfalama: `next_cursor` sıradaki öğenin konumudur. Backend'in cursor'ı opak bir
 * dizgedir; istemciler onu yalnızca geri gönderir, mock'ta da öyle kullanılmalı.
 */
export function paginate<T>(ctx: HandlerContext, items: readonly T[]): { items: T[]; next_cursor: string | null } {
  const rawLimit = ctx.req.query.get("limit");
  let limit = DEFAULT_LIMIT;
  if (rawLimit !== null && rawLimit !== "") {
    if (!/^\d+$/.test(rawLimit) || Number(rawLimit) < 1 || Number(rawLimit) > MAX_LIMIT) {
      throw invalid(`'limit' 1 ile ${MAX_LIMIT} arasında olmalı.`);
    }
    limit = Number(rawLimit);
  }
  const rawCursor = ctx.req.query.get("cursor");
  let start = 0;
  if (rawCursor) {
    const match = /^o(\d+)$/.exec(rawCursor);
    if (!match) throw new MockError(400, "INVALID_CURSOR", "Sayfa imleci geçersiz.");
    start = Number(match[1]);
  }
  const page = items.slice(start, start + limit);
  const next = start + limit < items.length ? `o${start + limit}` : null;
  return { items: page, next_cursor: next };
}

function bodyObject(ctx: HandlerContext): Record<string, unknown> {
  const body = ctx.req.body;
  if (body === undefined || body === null) return {};
  if (typeof body !== "object" || Array.isArray(body)) throw invalid("Gövde bir JSON nesnesi olmalı.");
  return body as Record<string, unknown>;
}

interface StringRule {
  min?: number;
  max?: number;
}

export function requiredString(ctx: HandlerContext, field: string, rule: StringRule = {}): string {
  const value = bodyObject(ctx)[field];
  if (typeof value !== "string") throw invalid(`'${field}' zorunlu bir metin.`);
  checkLength(field, value, rule);
  return value;
}

export function optionalString(ctx: HandlerContext, field: string, rule: StringRule = {}): string | null {
  const value = bodyObject(ctx)[field];
  if (value === undefined || value === null) return null;
  if (typeof value !== "string") throw invalid(`'${field}' bir metin olmalı.`);
  checkLength(field, value, rule);
  return value;
}

export function optionalInt(ctx: HandlerContext, field: string): number | null {
  const value = bodyObject(ctx)[field];
  if (value === undefined || value === null) return null;
  if (typeof value !== "number" || !Number.isInteger(value)) throw invalid(`'${field}' bir tam sayı olmalı.`);
  return value;
}

export function requiredEnum<const T extends string>(ctx: HandlerContext, field: string, values: readonly T[]): T {
  const value = bodyObject(ctx)[field];
  if (typeof value !== "string" || !(values as readonly string[]).includes(value)) {
    throw invalid(`'${field}' şunlardan biri olmalı: ${values.join(", ")}.`);
  }
  return value as T;
}

function checkLength(field: string, value: string, { min = 0, max }: StringRule): void {
  if (value.trim().length < min) throw invalid(`'${field}' en az ${min} karakter olmalı.`);
  if (max !== undefined && value.length > max) throw invalid(`'${field}' en fazla ${max} karakter olabilir.`);
}
