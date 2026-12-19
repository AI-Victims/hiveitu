export const NETWORK_ERROR_MESSAGE =
  "Sunucuya ulaşılamadı. İnternet bağlantınızı kontrol edip tekrar deneyin.";

interface ErrorEnvelope {
  error?: {
    code?: unknown;
    message?: unknown;
  };
}

const MESSAGES: Record<string, string> = {
  COURSE_LIST_NOT_AVAILABLE: "Bu dönemin ders listesi henüz yüklenmedi.",
  COURSE_NOT_FOUND: "Ders bulunamadı.",
  FORBIDDEN: "Bu işlem yalnızca öğrenci hesapları için kullanılabilir.",
  VALIDATION_ERROR:
    "Gönderilen bilgiler geçerli değil. Lütfen seçiminizi kontrol edin.",
  INVALID_CURSOR:
    "Liste yenilenirken sayfa bilgisi geçersiz oldu. Lütfen tekrar deneyin.",
};

export class CatalogApiError extends Error {
  readonly status: number;
  readonly code: string | null;
  readonly userMessage: string;

  constructor(status: number, code: string | null, userMessage: string) {
    super(userMessage);
    this.name = "CatalogApiError";
    this.status = status;
    this.code = code;
    this.userMessage = userMessage;
  }
}

export function extractErrorCode(error: unknown): string | null {
  if (!error || typeof error !== "object") return null;
  const envelope = error as ErrorEnvelope;
  return typeof envelope.error?.code === "string" ? envelope.error.code : null;
}

export function errorMessage(error: unknown, fallback: string): string {
  if (error instanceof CatalogApiError) return error.userMessage;
  if (error instanceof TypeError) return NETWORK_ERROR_MESSAGE;

  const envelope = (error && typeof error === "object" ? error : undefined) as
    | ErrorEnvelope
    | undefined;
  const code =
    typeof envelope?.error?.code === "string" ? envelope.error.code : null;
  const serverMessage =
    typeof envelope?.error?.message === "string" &&
    envelope.error.message.trim() !== ""
      ? envelope.error.message
      : null;

  if (code === "SECTION_INVALID") {
    return (
      serverMessage ?? "Seçilen şube bu dersin aktif şubeleri arasında yok."
    );
  }
  if (code && MESSAGES[code]) {
    return MESSAGES[code];
  }
  return serverMessage ?? fallback;
}

export function isCatalogUnavailable(error: unknown): boolean {
  return (
    error instanceof CatalogApiError &&
    error.code === "COURSE_LIST_NOT_AVAILABLE"
  );
}

export function isCourseNotFound(error: unknown): boolean {
  return error instanceof CatalogApiError && error.code === "COURSE_NOT_FOUND";
}

export function isForbiddenError(error: unknown): boolean {
  return (
    error instanceof CatalogApiError &&
    (error.status === 403 || error.code === "FORBIDDEN")
  );
}
