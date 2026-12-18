export const NETWORK_ERROR = "NETWORK_ERROR";

export const FORBIDDEN_MESSAGE = "Bu sayfa yalnızca yöneticiler içindir.";

/** Bilinmeyen kodlar (422 dahil) için: sunucu metni yerine genel mesaj. */
export const GENERIC_MESSAGE = "İşlem tamamlanamadı. Lütfen tekrar deneyin.";

/** Sunucu `details.expected_columns` göndermezse kullanılan sütunlar (ADR-0011 §3). */
export const EXPECTED_COLUMNS = ["course_code", "course_name", "crn", "instructor"];

const MESSAGES: Record<string, string> = {
  [NETWORK_ERROR]: "Sunucuya ulaşılamadı. İnternet bağlantınızı kontrol edip tekrar deneyin.",
  FORBIDDEN: FORBIDDEN_MESSAGE,
  TERM_INVALID: "Dönem kodu (en fazla 32 karakter) ve dönem adı (en fazla 64 karakter) boş olamaz.",
  CATALOG_IMPORT_CONFLICT: "Bu dönem için aynı anda başka bir yükleme yapıldı. Biraz bekleyip tekrar deneyin.",
};

export class AdminCatalogApiError extends Error {
  constructor(
    readonly status: number | null,
    readonly code: string | null,
    readonly details: Record<string, unknown> = {},
  ) {
    super(code ?? `HTTP ${status}`);
    this.name = "AdminCatalogApiError";
  }
}

export function toAdminCatalogApiError(error: unknown, status: number | undefined): AdminCatalogApiError {
  const body = (error as { error?: { code?: unknown; details?: unknown } } | null)?.error;
  const details =
    body?.details && typeof body.details === "object" ? (body.details as Record<string, unknown>) : {};
  return new AdminCatalogApiError(status ?? null, typeof body?.code === "string" ? body.code : null, details);
}

export function isForbidden(error: unknown): boolean {
  return error instanceof AdminCatalogApiError && error.status === 403;
}

function expectedColumns(details: Record<string, unknown>): string[] {
  const value = details.expected_columns;
  return Array.isArray(value) && value.length > 0 && value.every((c) => typeof c === "string")
    ? (value as string[])
    : EXPECTED_COLUMNS;
}

export function errorMessage(error: unknown): string {
  if (!(error instanceof AdminCatalogApiError)) return GENERIC_MESSAGE;
  // Boş, okunamayan, UTF-8 olmayan, sütunları yanlış ya da 2 MB'ı aşan dosyanın hepsi bu kodla gelir.
  if (error.code === "CSV_INVALID") {
    return (
      "Dosya okunamadı ya da sütunları yanlış. Dosya UTF-8 CSV olmalı; beklenen sütunlar: " +
      expectedColumns(error.details).join(", ")
    );
  }
  const mapped = error.code ? MESSAGES[error.code] : undefined;
  if (mapped) return mapped;
  if (error.status === 403) return FORBIDDEN_MESSAGE;
  return GENERIC_MESSAGE;
}
