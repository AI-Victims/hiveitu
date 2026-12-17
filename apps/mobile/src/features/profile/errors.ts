/**
 * API hata zarfını (ADR-0008) ekranda gösterilecek bir hataya çevirir. `notifications/errors.ts`
 * ile aynıdır; ortak bir `src/lib` dosyasına taşımak bu issue'nun kapsamı dışında.
 */
import type { ApiErrorResponse } from "@hiveitu/shared";

export const NETWORK_ERROR_MESSAGE = "Sunucuya ulaşılamadı. İnternet bağlantınızı kontrol edin.";

export class ApiError extends Error {
  constructor(
    readonly status: number,
    readonly code: string | null,
    message: string,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

interface ClientResult<T> {
  data?: T;
  error?: unknown;
  response?: { status: number };
}

function toApiError(result: ClientResult<unknown>, fallback: string): ApiError {
  const body = (result.error as Partial<ApiErrorResponse> | undefined)?.error;
  return new ApiError(
    result.response?.status ?? 0,
    typeof body?.code === "string" ? body.code : null,
    typeof body?.message === "string" && body.message ? body.message : fallback,
  );
}

/** Başarılı yanıtın gövdesini döner; hata varsa `ApiError` fırlatır. */
export function unwrap<T>(result: ClientResult<T>, fallback: string): T {
  if (result.error !== undefined || result.data === undefined) throw toApiError(result, fallback);
  return result.data;
}

/** Gövdesiz (204) yanıtlar için. */
export function ensureOk(result: ClientResult<unknown>, fallback: string): void {
  if (result.error !== undefined) throw toApiError(result, fallback);
}

/** Sunucu mesajı varsa onu, ağ hatasında bağlantı mesajını döner. */
export function errorMessage(error: unknown): string {
  return error instanceof ApiError ? error.message : NETWORK_ERROR_MESSAGE;
}
