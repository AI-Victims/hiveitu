/**
 * API hata zarfını (ADR-0008) ekranda gösterilecek bir hataya çevirir. Bildirimlerdeki
 * yardımcıyla aynı; feature'lar arası import yalnızca `index.ts` üzerinden olduğu için kopya.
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

/** Başarılı yanıtın gövdesini döner; hata varsa `ApiError` fırlatır. */
export function unwrap<T>(result: ClientResult<T>, fallback: string): T {
  if (result.error !== undefined || result.data === undefined) {
    const body = (result.error as Partial<ApiErrorResponse> | undefined)?.error;
    throw new ApiError(
      result.response?.status ?? 0,
      typeof body?.code === "string" ? body.code : null,
      typeof body?.message === "string" && body.message ? body.message : fallback,
    );
  }
  return result.data;
}

/** Sunucu mesajı varsa onu, ağ hatasında bağlantı mesajını döner. */
export function errorMessage(error: unknown): string {
  return error instanceof ApiError ? error.message : NETWORK_ERROR_MESSAGE;
}
