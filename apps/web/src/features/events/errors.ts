export const NETWORK_ERROR_MESSAGE =
  "Sunucuya ulaşılamadı. İnternet bağlantınızı kontrol edip tekrar deneyin.";

const MESSAGES: Record<string, string> = {
  NOT_CLUB_REPRESENTATIVE: "Bu kulüp adına etkinlik yönetme yetkiniz yok.",
  LOCATION_NOT_FOUND: "Seçilen kampüs lokasyonu bulunamadı.",
  EVENT_ENDS_BEFORE_START: "Bitiş, başlangıçtan sonra olmalı.",
  CLUB_NOT_FOUND: "Kulüp bulunamadı.",
  EVENT_NOT_FOUND: "Etkinlik bulunamadı.",
  EVENT_CANCELLED: "Bu etkinlik iptal edildi; değişiklik yapılamaz.",
  INVALID_RANGE: "Tarih aralığı geçersiz.",
  FORBIDDEN: "Bu işlem için yetkiniz yok.",
  UNAUTHORIZED: "Bu işlem için giriş yapmalısınız.",
  INVALID_CURSOR: "Sayfa bilgisi geçersizleşti. Sayfayı yenileyin.",
  VALIDATION_ERROR: "Girdiğiniz bilgiler geçerli değil. Alanları kontrol edin.",
};

interface ErrorEnvelope {
  error?: {
    code?: string;
    message?: string;
  };
}

export class EventApiError extends Error {
  readonly code?: string;
  readonly status?: number;
  readonly isNetworkError: boolean;

  constructor(
    message: string,
    options: { code?: string; status?: number; isNetworkError?: boolean } = {},
  ) {
    super(message);
    this.name = "EventApiError";
    this.code = options.code;
    this.status = options.status;
    this.isNetworkError = Boolean(options.isNetworkError);
  }
}

export function extractErrorCode(error: unknown): string | undefined {
  if (error instanceof EventApiError) {
    return error.code;
  }
  const envelope = error as ErrorEnvelope | undefined;
  return typeof envelope?.error?.code === "string" ? envelope.error.code : undefined;
}

function resolveMessage(
  code: string | undefined,
  serverMessage: string | undefined,
  fallback: string,
): string {
  if (code) {
    const mapped = MESSAGES[code];
    if (mapped) {
      return mapped;
    }
  }
  if (typeof serverMessage === "string" && serverMessage.trim().length > 0) {
    return serverMessage;
  }
  return fallback;
}

export function errorMessage(error: unknown, fallback: string): string {
  if (error instanceof EventApiError) {
    if (error.isNetworkError) {
      return NETWORK_ERROR_MESSAGE;
    }
    return resolveMessage(error.code, error.message, fallback);
  }
  const envelope = error as ErrorEnvelope | undefined;
  return resolveMessage(extractErrorCode(error), envelope?.error?.message, fallback);
}

export function toEventApiError(error: unknown, fallback: string, status?: number): EventApiError {
  return new EventApiError(errorMessage(error, fallback), {
    code: extractErrorCode(error),
    status,
  });
}

export function toNetworkApiError(): EventApiError {
  return new EventApiError(NETWORK_ERROR_MESSAGE, { isNetworkError: true });
}
