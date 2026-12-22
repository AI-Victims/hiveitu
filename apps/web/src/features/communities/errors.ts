import type { components } from "@hiveitu/shared";

type ApiErrorBody = components["schemas"]["ErrorResponse"];

export const NETWORK_ERROR_MESSAGE =
  "Sunucuya ulaşılamadı. İnternet bağlantınızı kontrol edip tekrar deneyin.";

const FALLBACK_ERROR_MESSAGE = "İşlem tamamlanamadı. Lütfen tekrar deneyin.";

const MESSAGES: Record<string, string> = {
  NETWORK_ERROR: NETWORK_ERROR_MESSAGE,
  UNAUTHORIZED: "Bu işlem için giriş yapmalısınız.",
  FORBIDDEN: "Bu işlem için yetkiniz yok.",
  COMMUNITY_NOT_FOUND: "Topluluk bulunamadı.",
  COURSE_NOT_FOUND: "Ders bulunamadı.",
  USER_NOT_FOUND: "Kullanıcı bulunamadı.",
  USER_NOT_VERIFIED: "E-postası doğrulanmamış bir hesap moderatör yapılamaz.",
  ANNOUNCEMENT_NOT_FOUND: "Duyuru bulunamadı.",
  THREAD_NOT_FOUND: "Tartışma başlığı bulunamadı.",
  COMMUNITY_MEMBERS_ONLY: "Bu içeriği görmek için topluluğa katılın.",
  THREAD_REMOVED: "Bu başlık bir moderatör tarafından kaldırıldı; yeni yorum yazılamaz.",
  COMMENT_NOT_FOUND: "Yorum bulunamadı.",
  INVALID_CURSOR: "Liste bilgisi geçersizleşti. Sayfayı yenileyin.",
  INVALID_SINCE: "Otomatik yenileme bilgisi geçersizleşti. Sayfayı yenileyin.",
  SINCE_WITH_CURSOR: "Liste bilgisi geçersizleşti. Sayfayı yenileyin.",
  VALIDATION_ERROR: "Girdiğiniz bilgiler geçerli değil. Alanları kontrol edin.",
  ALREADY_REPORTED: "Bu içeriği zaten bildirdiniz.",
  CANNOT_REPORT_OWN_ITEM: "Kendi içeriğinizi bildiremezsiniz.",
  ITEM_REMOVED: "Bu içerik zaten moderatör tarafından kaldırıldı.",
};

export class CommunitiesApiError extends Error {
  readonly status: number;
  readonly code: string | null;
  readonly details: Record<string, unknown> | null;

  constructor(
    message: string,
    status: number,
    code: string | null,
    details: Record<string, unknown> | null = null,
  ) {
    super(message);
    this.name = "CommunitiesApiError";
    this.status = status;
    this.code = code;
    this.details = details;
  }
}

export function errorCode(error: unknown): string | null {
  if (error instanceof CommunitiesApiError) return error.code;
  const envelope = error as Partial<ApiErrorBody> | undefined;
  return typeof envelope?.error?.code === "string" ? envelope.error.code : null;
}

export function errorMessage(error: unknown, fallback = FALLBACK_ERROR_MESSAGE): string {
  if (error instanceof CommunitiesApiError) return error.message;
  if (error instanceof TypeError) return NETWORK_ERROR_MESSAGE;
  const envelope = error as Partial<ApiErrorBody> | undefined;
  const code = envelope?.error?.code;
  if (typeof code === "string" && MESSAGES[code]) return MESSAGES[code];
  const serverMessage = envelope?.error?.message;
  if (typeof serverMessage === "string" && serverMessage.trim() !== "") return serverMessage;
  if (error instanceof Error && error.message) return error.message;
  return fallback;
}

/** Başlık/yorum bildirimi için kullanıcıya gösterilecek Türkçe mesaj. */
export function reportErrorMessage(error: unknown): string {
  if (errorCode(error) === "VALIDATION_ERROR") {
    return "Bildirim gerekçesi 1–500 karakter olmalı.";
  }
  return errorMessage(error, "Bildirim gönderilemedi.");
}

/** Sabitleme hatası. Sınır mesajı (`PIN_LIMIT_REACHED`) sunucudan gelir. */
export function pinErrorMessage(error: unknown): string {
  // Bu kodun genel mesajı yorum yazmayı anlatır.
  if (errorCode(error) === "THREAD_REMOVED") return "Bu başlık kaldırıldı; sabitlenemez.";
  return errorMessage(error);
}

export function toApiError(
  error: unknown,
  response?: Response,
  fallback = FALLBACK_ERROR_MESSAGE,
): CommunitiesApiError {
  if (error instanceof CommunitiesApiError) return error;
  const envelope = error as Partial<ApiErrorBody> | undefined;
  const code = typeof envelope?.error?.code === "string" ? envelope.error.code : null;
  const details =
    envelope?.error?.details && typeof envelope.error.details === "object"
      ? envelope.error.details
      : null;
  const mapped = code ? MESSAGES[code] : undefined;
  const serverMessage =
    typeof envelope?.error?.message === "string" ? envelope.error.message : undefined;
  return new CommunitiesApiError(
    mapped ?? serverMessage ?? fallback,
    response?.status ?? 0,
    code,
    details,
  );
}

export function toNetworkError(): CommunitiesApiError {
  return new CommunitiesApiError(NETWORK_ERROR_MESSAGE, 0, "NETWORK_ERROR");
}

export function isNotMember(error: unknown): boolean {
  return errorCode(error) === "COMMUNITY_MEMBERS_ONLY";
}
