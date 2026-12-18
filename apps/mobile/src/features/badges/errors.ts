/**
 * API hata zarfını (ADR-0008) ekranda gösterilecek Türkçe mesaja çevirir. Feature'lar arası import
 * yalnızca `index.ts` üzerinden olduğu için `unwrap` kalıbı listings'tekinin kopyası.
 * `OUTSIDE_CHECKIN_RADIUS` burada yok: sunucunun mesajı mesafeyi ve yarıçapı zaten Türkçe söylüyor.
 */
import type { ApiErrorResponse } from "@hiveitu/shared";

export const NETWORK_ERROR_MESSAGE = "Sunucuya ulaşılamadı. İnternet bağlantınızı kontrol edin.";

const MESSAGES: Record<string, string> = {
  LOCATION_NOT_FOUND: "Bu kampüs lokasyonu artık yok.",
  DEMO_MODE_FORBIDDEN: "Konum okunmadan check-in yalnızca demo hesaplarında yapılabilir.",
  VALIDATION_ERROR: "Konum bilgisi geçerli değil. Tekrar deneyin.",
};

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
    const code = typeof body?.code === "string" ? body.code : null;
    const serverMessage = typeof body?.message === "string" && body.message ? body.message : null;
    throw new ApiError(
      result.response?.status ?? 0,
      code,
      (code ? MESSAGES[code] : undefined) ?? serverMessage ?? fallback,
    );
  }
  return result.data;
}

/** Bilinen kodda Türkçe metni, yoksa sunucu mesajını, ağ hatasında bağlantı mesajını döner. */
export function errorMessage(error: unknown): string {
  return error instanceof ApiError ? error.message : NETWORK_ERROR_MESSAGE;
}
