/**
 * API hata zarfını (ADR-0008) ekranda gösterilecek bir hataya çevirir. `notifications/errors.ts` ile
 * aynıdır; feature'lar birbirinin iç dosyasını kullanamadığı için iki kopya var.
 */
import type { ApiErrorResponse } from "@hiveitu/shared";

export const NETWORK_ERROR_MESSAGE =
  "Sunucuya ulaşılamadı. İnternet bağlantınızı kontrol edip tekrar deneyin.";

export class ApiError extends Error {
  readonly status: number;
  readonly code: string | null;

  constructor(status: number, code: string | null, message: string) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.code = code;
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

/** İstek hiç yanıt almadan düşerse (ağ hatası) bağlantı mesajıyla hata fırlatır. */
async function send<T>(call: () => Promise<ClientResult<T>>): Promise<ClientResult<T>> {
  try {
    return await call();
  } catch {
    throw new ApiError(0, null, NETWORK_ERROR_MESSAGE);
  }
}

/** Başarılı yanıtın gövdesini döner; hata varsa `ApiError` fırlatır. */
export async function unwrap<T>(
  call: () => Promise<ClientResult<T>>,
  fallback: string,
): Promise<T> {
  const result = await send(call);
  if (result.error !== undefined || result.data === undefined) {
    throw toApiError(result, fallback);
  }
  return result.data;
}

/** Gövdesiz (204) yanıtlar için. */
export async function ensureOk(
  call: () => Promise<ClientResult<unknown>>,
  fallback: string,
): Promise<void> {
  const result = await send(call);
  if (result.error !== undefined) {
    throw toApiError(result, fallback);
  }
}

export function errorMessage(error: unknown): string {
  return error instanceof ApiError ? error.message : NETWORK_ERROR_MESSAGE;
}
