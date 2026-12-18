const MESSAGES: Record<string, string> = {
  NETWORK_ERROR: "Sunucuya ulaşılamadı. İnternet bağlantınızı kontrol edip tekrar deneyin.",
  LLM_UNAVAILABLE:
    "Şu an yeni cevap üretilemiyor; daha önce sorulmuş sorular yine cevaplanabilir. Biraz sonra tekrar deneyin.",
  SLIDES_INDEX_UNAVAILABLE: "Slayt arama servisi şu an kullanılamıyor. Biraz sonra tekrar deneyin.",
  DOCUMENT_NOT_FOUND: "Doküman bulunamadı. Kaldırılmış olabilir.",
  COURSE_NOT_FOUND: "Ders bulunamadı.",
  NOT_COMMUNITY_MEMBER: "Bu dersin dokümanları yalnızca topluluk üyelerine açıktır.",
  FORBIDDEN: "Topluluğa yalnızca öğrenci hesapları katılabilir.",
  VALIDATION_ERROR: "Soru geçerli değil. Boş olmayan, en fazla 1000 karakterlik bir soru yazın.",
  COURSE_LIST_NOT_AVAILABLE: "Bu dönemin ders listesi henüz yüklenmedi.",
  INVALID_CURSOR: "Liste yüklenirken sayfa bilgisi geçersiz oldu. Tekrar deneyin.",
};

export class SlidesApiError extends Error {
  constructor(
    readonly status: number,
    readonly code: string | null,
    /** Sunucunun Türkçe, gösterilebilir mesajı (ADR-0008); bilinmeyen kodlarda gösterilir. */
    readonly serverMessage: string | null = null,
  ) {
    super(code ?? `HTTP ${status}`);
    this.name = "SlidesApiError";
  }
}

export function errorCode(error: unknown): string | null {
  const code = (error as { error?: { code?: unknown } } | null)?.error?.code;
  return typeof code === "string" ? code : null;
}

export function errorText(error: unknown): string | null {
  const message = (error as { error?: { message?: unknown } } | null)?.error?.message;
  return typeof message === "string" && message.trim() !== "" ? message : null;
}

/** Doküman ekleme, değiştirme ve kaldırma; soruya özel `VALIDATION_ERROR` metnini de ezer. */
/** Asistan cevabı bildirimi (#42) için özel mesajlar. */
export const REPORT_MESSAGES: Record<string, string> = {
  NETWORK_ERROR: MESSAGES.NETWORK_ERROR ?? "Sunucuya ulaşılamadı. İnternet bağlantınızı kontrol edip tekrar deneyin.",
  VALIDATION_ERROR: "Bildirim gerekçesi 1–500 karakter olmalı.",
  ALREADY_REPORTED: "Bu cevabı zaten bildirdiniz.",
  CANNOT_REPORT_OWN_ITEM: "Kendi cevabınızı bildiremezsiniz.",
  ITEM_REMOVED: "Bu cevap zaten moderatör tarafından kaldırıldı.",
  ANSWER_VERSION_OUTDATED: "Cevap bu arada güncellendi; sayfayı yenileyip tekrar deneyin.",
};

export const DOCUMENT_MESSAGES: Record<string, string> = {
  SHARE_CONSENT_REQUIRED: "Dokümanı paylaşmak için paylaşım onayı vermelisiniz.",
  DOCUMENT_NOT_PDF: "Yalnızca PDF dosyası yüklenebilir.",
  DOCUMENT_UNREADABLE: "PDF açılamadı. Dosya bozuk ya da parolayla korunuyor olabilir.",
  DOCUMENT_NO_TEXT: "PDF'te okunabilir metin bulunamadı. Taranmış slaytlar desteklenmiyor.",
  DOCUMENT_TOO_LARGE: "Dosya 20 MB'tan büyük olamaz.",
  SLIDES_INDEX_UNAVAILABLE: "Doküman şu an işlenemiyor; slayt servisi kullanılamıyor. Biraz sonra tekrar deneyin.",
  NOT_COMMUNITY_MODERATOR:
    "Doküman eklemek, değiştirmek ve kaldırmak için bu dersin topluluk moderatörü ya da yönetici olmalısınız.",
  VALIDATION_ERROR: "Gönderilen bilgiler geçerli değil. Başlığı (1–200 karakter), dosyayı ve onayı kontrol edin.",
};

export function errorMessage(error: unknown, overrides: Record<string, string> = {}): string {
  const apiError = error instanceof SlidesApiError ? error : null;
  // Kodsuz 413 gövdeyi okumayan bir vekil sunucudan gelebilir.
  const code = apiError?.code ?? (apiError?.status === 413 ? "DOCUMENT_TOO_LARGE" : null);
  const known = code ? (overrides[code] ?? MESSAGES[code]) : undefined;
  return known ?? apiError?.serverMessage ?? "Bir hata oluştu. Lütfen tekrar deneyin.";
}

/** Sonraki sayfa hatasında o sayfa yeniden istenir; imleç geçersizse liste baştan yüklenir. */
export function retryPages(query: {
  error: unknown;
  isFetchNextPageError: boolean;
  fetchNextPage: () => Promise<unknown>;
  refetch: () => Promise<unknown>;
}): Promise<unknown> {
  const invalidCursor = query.error instanceof SlidesApiError && query.error.code === "INVALID_CURSOR";
  return query.isFetchNextPageError && !invalidCursor ? query.fetchNextPage() : query.refetch();
}

export function isNotMember(error: unknown): boolean {
  return error instanceof SlidesApiError && error.code === "NOT_COMMUNITY_MEMBER";
}

/** Sorgular: 4xx yeniden denenmez; ağ hatası ve 5xx en fazla bir kez. */
export function retryOnce(failureCount: number, error: unknown): boolean {
  if (error instanceof SlidesApiError && error.status >= 400 && error.status < 500) return false;
  return failureCount < 1;
}
