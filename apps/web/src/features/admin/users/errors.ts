export const NETWORK_ERROR = "NETWORK_ERROR";

export const FORBIDDEN_MESSAGE = "Bu sayfa yalnızca yöneticiler içindir.";

/** Bilinmeyen kodlar (422 dahil) için: sunucu metni yerine genel mesaj. */
export const GENERIC_MESSAGE = "İşlem tamamlanamadı. Lütfen tekrar deneyin.";

const MESSAGES: Record<string, string> = {
  [NETWORK_ERROR]: "Sunucuya ulaşılamadı. İnternet bağlantınızı kontrol edip tekrar deneyin.",
  FORBIDDEN: FORBIDDEN_MESSAGE,
  ADMIN_SELF_DEMOTION: "Kendi yönetici rolünüzü kaldıramazsınız.",
  ADMIN_SELF_SUSPENSION: "Kendi hesabınızı askıya alamazsınız.",
  USER_NOT_VERIFIED: "E-postası doğrulanmamış bir hesabın rolleri değiştirilemez.",
  CLUB_ROLE_MANAGED:
    "Kulüp temsilcisi rolü kulüp üyeliğinden gelir; kulübün temsilcileri üzerinden atayın veya geri alın.",
  USER_NOT_FOUND: "Kullanıcı bulunamadı.",
  INVALID_CURSOR: "Sayfa bilgisi geçersizleşti. Listeyi yenileyin.",
};

export class AdminUsersApiError extends Error {
  constructor(
    readonly status: number | null,
    readonly code: string | null,
  ) {
    super(code ?? `HTTP ${status}`);
    this.name = "AdminUsersApiError";
  }
}

export function toAdminUsersApiError(error: unknown, status: number | undefined): AdminUsersApiError {
  const body = (error as { error?: { code?: unknown } } | null)?.error;
  return new AdminUsersApiError(status ?? null, typeof body?.code === "string" ? body.code : null);
}

export function isForbidden(error: unknown): boolean {
  return error instanceof AdminUsersApiError && error.status === 403;
}

export function errorMessage(error: unknown): string {
  if (!(error instanceof AdminUsersApiError)) return GENERIC_MESSAGE;
  const mapped = error.code ? MESSAGES[error.code] : undefined;
  if (mapped) return mapped;
  if (error.status === 403) return FORBIDDEN_MESSAGE;
  return GENERIC_MESSAGE;
}
