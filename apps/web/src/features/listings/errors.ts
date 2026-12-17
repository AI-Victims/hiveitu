export const NETWORK_ERROR_MESSAGE =
  "Sunucuya ulaşılamadı. İnternet bağlantınızı kontrol edip tekrar deneyin.";

const MESSAGES: Record<string, string> = {
  LISTING_NOT_FOUND: "İlan bulunamadı.",
  NOT_LISTING_OWNER: "Bu işlemi yalnızca ilanı açan kişi yapabilir.",
  LISTING_IN_PAST: "İlanın zamanı gelecekte olmalıdır.",
  LISTING_STARTED: "İlanın başlangıç zamanı geçti.",
  LISTING_CANCELLED: "Bu ilan iptal edildi.",
  ITEM_REMOVED: "Bu ilan bir moderatör tarafından kaldırıldı.",
  CANNOT_JOIN_OWN_LISTING: "Kendi ilanınıza katılamazsınız.",
  LISTING_FULL: "İlanın kapasitesi doldu.",
  ALREADY_REPORTED: "Bu ilanı zaten bildirdiniz.",
  CANNOT_REPORT_OWN_ITEM: "Kendi ilanınızı bildiremezsiniz.",
  ITEM_NOT_FOUND: "Bildirilecek ilan bulunamadı.",
  FORBIDDEN: "Bu işlem için yetkiniz yok.",
  UNAUTHORIZED: "Bu işlem için giriş yapmalısınız.",
  INVALID_CURSOR: "Sayfa bilgisi geçersizleşti. Listeyi yenileyin.",
  VALIDATION_ERROR: "Girdiğiniz bilgiler geçerli değil. Alanları kontrol edin.",
};

interface ErrorEnvelope {
  error?: {
    code?: string;
    message?: string;
    details?: Record<string, unknown>;
  };
}

export class ListingApiError extends Error {
  readonly code?: string;
  readonly status?: number;
  readonly details?: Record<string, unknown>;
  readonly isNetworkError: boolean;

  constructor(
    message: string,
    options: {
      code?: string;
      status?: number;
      details?: Record<string, unknown>;
      isNetworkError?: boolean;
    } = {},
  ) {
    super(message);
    this.name = "ListingApiError";
    this.code = options.code;
    this.status = options.status;
    this.details = options.details;
    this.isNetworkError = Boolean(options.isNetworkError);
  }
}

export function extractErrorCode(error: unknown): string | undefined {
  if (error instanceof ListingApiError) {
    return error.code;
  }
  const envelope = error as ErrorEnvelope | undefined;
  return typeof envelope?.error?.code === "string" ? envelope.error.code : undefined;
}

function resolveMessage(
  code: string | undefined,
  details: Record<string, unknown> | undefined,
  serverMessage: string | undefined,
  fallback: string,
): string {
  if (code === "CAPACITY_BELOW_PARTICIPANTS") {
    const count = details?.participant_count;
    if (typeof count === "number") {
      return `Kapasite mevcut katılımcı sayısının (${count}) altına indirilemez.`;
    }
    return "Kapasite mevcut katılımcı sayısının altına indirilemez.";
  }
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
  if (error instanceof ListingApiError) {
    if (error.isNetworkError) {
      return NETWORK_ERROR_MESSAGE;
    }
    return resolveMessage(error.code, error.details, error.message, fallback);
  }
  const envelope = error as ErrorEnvelope | undefined;
  const code = extractErrorCode(error);
  return resolveMessage(code, envelope?.error?.details, envelope?.error?.message, fallback);
}

export function toListingApiError(
  error: unknown,
  fallback: string,
  status?: number,
): ListingApiError {
  const envelope = error as ErrorEnvelope | undefined;
  const code = extractErrorCode(error);
  const details = envelope?.error?.details;
  return new ListingApiError(errorMessage(error, fallback), {
    code,
    status,
    details,
    isNetworkError: false,
  });
}

export function toNetworkApiError(): ListingApiError {
  return new ListingApiError(NETWORK_ERROR_MESSAGE, { isNetworkError: true });
}
