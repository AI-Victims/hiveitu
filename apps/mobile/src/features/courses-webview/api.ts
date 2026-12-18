/**
 * Auth handoff (ADR-0003, T-11.1): mobil oturumdan tek kullanımlık bir kod alır. Kod 60 saniye
 * geçerlidir ve bir kez kullanılabilir; bu yüzden önbelleğe alınmaz, her açılışta yenisi istenir.
 */
import { getApi } from "@/lib/api";

export const HANDOFF_ERROR_MESSAGE = "Dersler açılamadı. Lütfen tekrar deneyin.";
export const NETWORK_ERROR_MESSAGE = "Sunucuya ulaşılamadı. İnternet bağlantınızı kontrol edin.";
export const RATE_LIMIT_MESSAGE = "Çok fazla deneme yapıldı. Biraz sonra tekrar deneyin.";

export class HandoffError extends Error {
  constructor(message: string) {
    super(message);
    this.name = "HandoffError";
  }
}

export async function createHandoffCode(): Promise<string> {
  const result = await getApi()
    .POST("/api/v1/auth/handoff")
    .catch(() => {
      throw new HandoffError(NETWORK_ERROR_MESSAGE);
    });
  const code = result.data?.handoff_code;
  if (result.error !== undefined || !code) {
    const message = (result.error as { error?: { message?: unknown } } | undefined)?.error?.message;
    if (typeof message === "string" && message) throw new HandoffError(message);
    // Mesajsız yanıtta en azından hız sınırını genel hatadan ayır.
    throw new HandoffError(
      result.response?.status === 429 ? RATE_LIMIT_MESSAGE : HANDOFF_ERROR_MESSAGE,
    );
  }
  return code;
}
