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
  INVALID_CURSOR: "Liste yüklenirken sayfa bilgisi geçersiz oldu. Tekrar deneyin.",
};

export class SlidesApiError extends Error {
  constructor(
    readonly status: number,
    readonly code: string | null,
  ) {
    super(code ?? `HTTP ${status}`);
    this.name = "SlidesApiError";
  }
}

export function errorCode(error: unknown): string | null {
  const code = (error as { error?: { code?: unknown } } | null)?.error?.code;
  return typeof code === "string" ? code : null;
}

export function errorMessage(error: unknown): string {
  const code = error instanceof SlidesApiError ? error.code : null;
  return (code && MESSAGES[code]) || "Bir hata oluştu. Lütfen tekrar deneyin.";
}

export function isNotMember(error: unknown): boolean {
  return error instanceof SlidesApiError && error.code === "NOT_COMMUNITY_MEMBER";
}

/** Sorgular: 4xx yeniden denenmez; ağ hatası ve 5xx en fazla bir kez. */
export function retryOnce(failureCount: number, error: unknown): boolean {
  if (error instanceof SlidesApiError && error.status >= 400 && error.status < 500) return false;
  return failureCount < 1;
}
