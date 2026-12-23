/**
 * WebView'daki web sayfasından gelen tipli mesajlar (ADR-0003 madde 3). Gönderen taraf:
 * `apps/web/src/embed/bridge.ts`. Web içeriğine güvenilmez: köken, tür ve alanlar doğrulanır.
 */
import { isEmbedPage } from "./embedUrl";

export type BridgeMessage = { type: "petition-pdf"; petitionId: number };

/** Geçerli bir mesajsa döner; başka kökenden, bilinmeyen türde veya bozuksa `null`. */
export function parseBridgeMessage(
  webBaseUrl: string,
  event: { data: string; url: string },
): BridgeMessage | null {
  if (!isEmbedPage(webBaseUrl, event.url)) return null;
  let value: unknown;
  try {
    value = JSON.parse(event.data);
  } catch {
    return null;
  }
  const { type, petitionId } = (value ?? {}) as { type?: unknown; petitionId?: unknown };
  if (type !== "petition-pdf") return null;
  if (typeof petitionId !== "number" || !Number.isSafeInteger(petitionId) || petitionId < 1) {
    return null;
  }
  return { type, petitionId };
}
