/**
 * Auth handoff (ADR-0003, T-11.1): mobil oturumdan tek kullanımlık bir kod alır. Kod 60 saniye
 * geçerlidir ve bir kez kullanılabilir; bu yüzden önbelleğe alınmaz, her açılışta yenisi istenir.
 */
import { getApi } from "@/lib/api";

export const HANDOFF_ERROR_MESSAGE = "Dersler açılamadı. Lütfen tekrar deneyin.";
export const NETWORK_ERROR_MESSAGE = "Sunucuya ulaşılamadı. İnternet bağlantınızı kontrol edin.";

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
    throw new HandoffError(
      typeof message === "string" && message ? message : HANDOFF_ERROR_MESSAGE,
    );
  }
  return code;
}
