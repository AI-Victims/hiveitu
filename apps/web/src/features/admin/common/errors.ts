export const NETWORK_ERROR = "NETWORK_ERROR";

export const FORBIDDEN_MESSAGE = "Bu sayfa yalnızca yöneticiler içindir.";
export const UNAUTHORIZED_MESSAGE = "Oturumunuzun süresi doldu. Lütfen tekrar giriş yapın.";
export const GENERIC_MESSAGE = "İşlem tamamlanamadı. Lütfen tekrar deneyin.";

/** Bilinen kodların Türkçe metni sunucu metnine göre önceliklidir. */
const MESSAGES: Record<string, string> = {
  [NETWORK_ERROR]: "Sunucuya ulaşılamadı. İnternet bağlantınızı kontrol edip tekrar deneyin.",
  FORBIDDEN: FORBIDDEN_MESSAGE,
  INVALID_CURSOR: "Sayfa bilgisi geçersizleşti. Sayfayı yenileyin.",
  CLUB_NAME_TAKEN: "Bu adla bir kulüp zaten var.",
  CLUB_NOT_FOUND: "Kulüp bulunamadı.",
  USER_NOT_FOUND: "Kullanıcı bulunamadı.",
  USER_NOT_VERIFIED: "E-postası doğrulanmamış bir hesap kulüp temsilcisi yapılamaz.",
  LOCATION_CODE_TAKEN: "Bu kısa adla bir kampüs noktası zaten var.",
  LOCATION_NOT_FOUND: "Kampüs noktası bulunamadı; liste yenilendi.",
  LOCATION_HAS_UPCOMING_EVENTS:
    "Bu noktada süren veya yaklaşan etkinlik var; önce etkinlikler taşınmalı ya da iptal edilmeli.",
};

export class AdminApiError extends Error {
  constructor(
    readonly status: number | null,
    readonly code: string | null,
    readonly serverMessage: string | null = null,
  ) {
    super(code ?? `HTTP ${status}`);
    this.name = "AdminApiError";
  }
}

export function toAdminApiError(error: unknown, status: number | undefined): AdminApiError {
  const body = (error as { error?: { code?: unknown; message?: unknown } } | null | undefined)?.error;
  return new AdminApiError(
    status ?? null,
    typeof body?.code === "string" ? body.code : null,
    typeof body?.message === "string" ? body.message : null,
  );
}

export function isForbidden(error: unknown): boolean {
  return error instanceof AdminApiError && error.status === 403;
}

export function errorMessage(error: unknown): string {
  if (!(error instanceof AdminApiError)) return GENERIC_MESSAGE;
  const mapped = error.code ? MESSAGES[error.code] : undefined;
  if (mapped) return mapped;
  if (error.status === 401) return UNAUTHORIZED_MESSAGE;
  if (error.status === 403) return FORBIDDEN_MESSAGE;
  // Sunucu metinleri Türkçedir (ör. 422 "Gönderilen veriler geçersiz.").
  const server = error.serverMessage?.trim();
  return server ? server : GENERIC_MESSAGE;
}
