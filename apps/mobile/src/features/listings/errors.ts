/**
 * API hata zarfını (ADR-0008) ekranda gösterilecek Türkçe mesaja çevirir. Metinler web'deki
 * (`apps/web/src/features/listings/errors.ts`) ile aynı; tek fark `LISTING_IN_PAST`: formun kendi
 * doğrulama mesajıyla aynı olsun diye "olmalı." (web: "olmalıdır."). Feature'lar arası import
 * yalnızca `index.ts` üzerinden olduğu için `unwrap` kalıbı events'tekinin kopyası.
 */
import type { ApiErrorResponse } from "@hiveitu/shared";

export const NETWORK_ERROR_MESSAGE = "Sunucuya ulaşılamadı. İnternet bağlantınızı kontrol edin.";

const MESSAGES: Record<string, string> = {
  LISTING_NOT_FOUND: "İlan bulunamadı.",
  NOT_LISTING_OWNER: "Bu işlemi yalnızca ilanı açan kişi yapabilir.",
  LISTING_IN_PAST: "İlanın zamanı gelecekte olmalı.",
  LISTING_STARTED: "İlanın başlangıç zamanı geçti.",
  LISTING_CANCELLED: "Bu ilan iptal edildi.",
  ITEM_REMOVED: "Bu ilan bir moderatör tarafından kaldırıldı.",
  CANNOT_JOIN_OWN_LISTING: "Kendi ilanınıza katılamazsınız.",
  LISTING_FULL: "İlanın kapasitesi doldu.",
  INVALID_CURSOR: "Sayfa bilgisi geçersizleşti. Listeyi yenileyin.",
  VALIDATION_ERROR: "Girdiğiniz bilgiler geçerli değil. Alanları kontrol edin.",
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

export function errorCode(error: unknown): string | null {
  return error instanceof ApiError ? error.code : null;
}
