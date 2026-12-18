export const NETWORK_ERROR = "NETWORK_ERROR";

export const FORBIDDEN_MESSAGE = "Bu sayfa yalnızca moderatörler ve yöneticiler içindir.";

const MESSAGES: Record<string, string> = {
  [NETWORK_ERROR]: "Sunucuya ulaşılamadı. İnternet bağlantınızı kontrol edip tekrar deneyin.",
  FORBIDDEN: FORBIDDEN_MESSAGE,
  CANNOT_MODERATE_OWN_ITEM:
    "Kendi içeriğiniz hakkında karar veremezsiniz; başka bir moderatör ya da yönetici karar verir.",
  ITEM_REMOVED: "Bu içerik zaten kaldırılmış; liste yenilendi.",
  MODERATION_ITEM_NOT_FOUND: "Moderasyon kaydı bulunamadı; liste yenilendi.",
  CHECK_NOT_UNCHECKED: "Bu içerik artık kontrol edilmiş durumda; liste yenilendi.",
  CHECK_NOT_FOUND: "İçerik kontrolü bulunamadı; liste yenilendi.",
  INVALID_CURSOR: "Sayfa bilgisi geçersizleşti. Listeyi yenileyin.",
};

/** Kayıt bu arada değişti: mesajla birlikte liste yenilenir. */
export const STALE_CODES = new Set([
  "ITEM_REMOVED",
  "MODERATION_ITEM_NOT_FOUND",
  "CHECK_NOT_UNCHECKED",
  "CHECK_NOT_FOUND",
]);

export class ModerationApiError extends Error {
  constructor(
    readonly status: number | null,
    readonly code: string | null,
    /** Sunucunun Türkçe, gösterilebilir mesajı (ADR-0008); bilinmeyen kodlarda gösterilir. */
    readonly serverMessage: string | null = null,
  ) {
    super(code ?? `HTTP ${status}`);
    this.name = "ModerationApiError";
  }
}

export function toModerationApiError(error: unknown, status: number | undefined): ModerationApiError {
  const body = (error as { error?: { code?: unknown; message?: unknown } } | null)?.error;
  const code = typeof body?.code === "string" ? body.code : null;
  const message = typeof body?.message === "string" && body.message.trim() !== "" ? body.message : null;
  return new ModerationApiError(status ?? null, code, message);
}

export function isForbidden(error: unknown): boolean {
  return error instanceof ModerationApiError && error.status === 403 && error.code !== "CANNOT_MODERATE_OWN_ITEM";
}

export function errorMessage(error: unknown, fallback: string): string {
  if (!(error instanceof ModerationApiError)) return fallback;
  const mapped = error.code ? MESSAGES[error.code] : undefined;
  if (mapped) return mapped;
  if (error.status === 403) return FORBIDDEN_MESSAGE;
  return error.serverMessage ?? fallback;
}
