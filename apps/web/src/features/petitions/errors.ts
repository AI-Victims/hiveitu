import type { components } from "@hiveitu/shared";

type ApiErrorBody = components["schemas"]["ErrorResponse"];

export const NETWORK_ERROR_MESSAGE =
  "Sunucuya ulaşılamadı. İnternet bağlantınızı kontrol edip tekrar deneyin.";

const FALLBACK_ERROR_MESSAGE = "İşlem tamamlanamadı. Lütfen tekrar deneyin.";
const UNAUTHORIZED_MESSAGE = "Bu işlem için giriş yapmalısınız.";
const FORBIDDEN_MESSAGE = "Dilekçe açma ve imzalama yalnızca öğrenci hesaplarına açıktır.";
const VALIDATION_MESSAGE = "Gönderilen bilgileri kontrol edin.";

/** Backend hata kodu → kullanıcıya gösterilecek Türkçe mesaj. */
const CODE_MESSAGES: Record<string, string> = {
  UNAUTHORIZED: UNAUTHORIZED_MESSAGE,
  FORBIDDEN: FORBIDDEN_MESSAGE,
  PETITION_NOT_FOUND: "Dilekçe bulunamadı.",
  COURSE_NOT_FOUND: "Ders bulunamadı.",
  PETITION_DUPLICATE_COURSE:
    "Bu ders için zaten bir dilekçe açılmış. Yeni dilekçe yerine mevcut dilekçeyi imzalayabilirsiniz.",
  COURSE_IN_CATALOG:
    "Bu ders katalogda var. Açılmayan ders yerine kontenjan veya şube dilekçesi açın.",
  PETITION_ALREADY_SIGNED: "Bu dilekçeyi zaten imzaladınız.",
  PETITION_NOT_CREATOR: "Bu işlemi yalnızca dilekçeyi açan kişi yapabilir.",
  LLM_UNAVAILABLE: "Yapay zekâ şu an kullanılamıyor.",
  AI_USER_LIMIT_REACHED: "Bugünkü AI kullanım hakkınız doldu. Hakkınız her gün saat 03:00'te (Türkiye saati) yenilenir.",
  VALIDATION_ERROR: VALIDATION_MESSAGE,
};

/** Kod yoksa veya tanınmıyorsa HTTP durumuna göre mesaj. */
const STATUS_MESSAGES: Record<number, string> = {
  401: UNAUTHORIZED_MESSAGE,
  403: FORBIDDEN_MESSAGE,
  404: "Aradığınız kayıt bulunamadı.",
  409: "Bu işlem mevcut kayıtla çakışıyor.",
  422: VALIDATION_MESSAGE,
  503: "Hizmet şu an kullanılamıyor. Biraz sonra tekrar deneyin.",
};

export class PetitionApiError extends Error {
  constructor(
    message: string,
    readonly status: number,
    readonly code: string | null,
    readonly details: Record<string, unknown> | null = null,
  ) {
    super(message);
    this.name = "PetitionApiError";
  }
}

/** openapi-fetch hata gövdesini Türkçe mesajlı `PetitionApiError`'a çevirir. */
export function toApiError(error: unknown, response?: Response): PetitionApiError {
  if (error instanceof PetitionApiError) return error;
  const body = error as Partial<ApiErrorBody> | undefined;
  const status = response?.status ?? 0;
  const code = typeof body?.error?.code === "string" ? body.error.code : null;
  const serverMessage =
    typeof body?.error?.message === "string" && body.error.message.trim() !== ""
      ? body.error.message
      : null;
  const details =
    body?.error?.details && typeof body.error.details === "object" ? body.error.details : null;
  const message =
    (code && CODE_MESSAGES[code]) ?? serverMessage ?? STATUS_MESSAGES[status] ?? FALLBACK_ERROR_MESSAGE;
  return new PetitionApiError(message, status, code, details);
}

/** 4xx hatalarda tekrar denenmez; diğerlerinde bir kez denenir. */
export function shouldRetry(failureCount: number, error: unknown): boolean {
  if (error instanceof PetitionApiError && error.status >= 400 && error.status < 500) return false;
  return failureCount < 1;
}

export function errorStatus(err: unknown): number | null {
  return err instanceof PetitionApiError ? err.status : null;
}

export function isUnauthorized(err: unknown): boolean {
  return err instanceof PetitionApiError && (err.status === 401 || err.code === "UNAUTHORIZED");
}

export function isNotFound(err: unknown): boolean {
  return err instanceof PetitionApiError && err.status === 404;
}

/** Ekranda gösterilecek mesaj; ağ hatasında (fetch TypeError) bağlantı mesajı. */
export function getErrorMessage(err: unknown, fallback = FALLBACK_ERROR_MESSAGE): string {
  if (err instanceof PetitionApiError) return err.message;
  if (err instanceof TypeError) return NETWORK_ERROR_MESSAGE;
  if (err instanceof Error && err.message) return err.message;
  return fallback;
}

/** PDF görüntüleme hataları: 403, 404, 409/422 ve ağ hatası ayrı mesajlar alır (FR-16). */
export function getPdfErrorMessage(err: unknown): string {
  if (err instanceof PetitionApiError) {
    if (err.status === 403) return "PDF'i almak için önce dilekçeyi imzalayın.";
    if (err.code === "PDF_LINK_INVALID") {
      return "PDF bağlantısının süresi dolmuş. Dilekçe sayfasından yeniden açın.";
    }
    if (err.status === 404) return "Dilekçe bulunamadı. Silinmiş olabilir.";
    if (err.status === 409 || err.status === 422) {
      return "PDF şu an oluşturulamadı. Sayfayı yenileyip tekrar deneyin.";
    }
    return err.message;
  }
  return getErrorMessage(err, "PDF açılamadı. Lütfen tekrar deneyin.");
}
